from __future__ import annotations

from dataclasses import dataclass
from logging import Logger
import time
from typing import Optional
from urllib.parse import quote_plus

from tracking_mcp.config import Settings
from tracking_mcp.models import BaiduPageSnapshot

try:
    from playwright.async_api import TimeoutError as PlaywrightTimeoutError
    from playwright.async_api import async_playwright
except ImportError as exc:  # pragma: no cover - 仅在未安装依赖时触发
    PlaywrightTimeoutError = Exception
    async_playwright = None
    PLAYWRIGHT_IMPORT_ERROR = exc
else:
    PLAYWRIGHT_IMPORT_ERROR = None

try:
    from playwright._impl._errors import TargetClosedError
except ImportError:  # pragma: no cover - 兼容不同版本 playwright
    TargetClosedError = Exception


TRACKING_READY_KEYWORDS = [
    "物流追踪",
    "物流信息",
    "最新",
    "快件",
    "快递",
    "派送",
    "派件",
    "揽收",
    "签收",
    "取件",
    "转运",
    "运单",
    "圆通",
    "顺丰",
    "中通",
    "韵达",
    "申通",
    "京东物流",
    "极兔",
    "德邦",
    "百世",
    "邮政",
]


@dataclass
class BaiduFetchError(RuntimeError):
    message: str
    snapshot: Optional[BaiduPageSnapshot] = None
    original_exc: Optional[BaseException] = None

    def __str__(self) -> str:
        return self.message


class BaiduTrackingClient:
    """负责访问百度搜索结果页并抓取可见文本。"""

    def __init__(self, settings: Settings, logger: Logger) -> None:
        self.settings = settings
        self.logger = logger

    async def fetch_snapshot(self, tracking_no: str) -> BaiduPageSnapshot:
        if async_playwright is None:
            raise BaiduFetchError(
                "当前环境未安装 playwright，请先执行 `pip install -r requirements.txt` 和 `python -m playwright install chromium`。"
            ) from PLAYWRIGHT_IMPORT_ERROR

        query = self._build_search_query(tracking_no)
        search_url = f"https://www.baidu.com/s?wd={quote_plus(query)}"
        self.logger.info("开始访问百度搜索页，tracking_no=%s, query=%s", tracking_no, query)

        browser = None
        context = None
        page = None
        visible_text = ""
        page_title = ""
        final_url = search_url
        screenshot_bytes = None

        try:
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(headless=self.settings.headless)
                context = await browser.new_context(
                    locale="zh-CN",
                    ignore_https_errors=True,
                    viewport={"width": 1440, "height": 1280},
                )
                page = await context.new_page()

                await page.goto(
                    search_url,
                    wait_until="domcontentloaded",
                    timeout=self.settings.timeout_ms,
                )

                try:
                    await page.wait_for_load_state(
                        "networkidle",
                        timeout=self.settings.settle_timeout_ms,
                    )
                except PlaywrightTimeoutError:
                    self.logger.debug("等待 networkidle 超时，继续读取页面文本。")

                await page.wait_for_timeout(self.settings.settle_delay_ms)

                visible_text = await self._wait_until_page_stable(page, tracking_no)
                page_title = await self._safe_title(page, default="")
                final_url = page.url
                screenshot_bytes = await self._safe_screenshot(page)

                self.logger.info("百度页面访问完成，tracking_no=%s", tracking_no)
                return BaiduPageSnapshot(
                    tracking_no=tracking_no,
                    final_url=final_url,
                    page_title=page_title,
                    visible_text=visible_text,
                    screenshot_bytes=screenshot_bytes,
                )
        except Exception as exc:
            if page is not None:
                visible_text = await self._safe_read_text(page, default=visible_text)
                page_title = await self._safe_title(page, default=page_title)
                final_url = page.url or final_url
                if screenshot_bytes is None:
                    screenshot_bytes = await self._safe_screenshot(page)

            raise BaiduFetchError(
                message="访问百度搜索结果页失败。",
                snapshot=BaiduPageSnapshot(
                    tracking_no=tracking_no,
                    final_url=final_url,
                    page_title=page_title,
                    visible_text=visible_text,
                    screenshot_bytes=screenshot_bytes,
                ),
                original_exc=exc,
            ) from exc
        finally:
            if context is not None:
                await self._safe_close_context(context)
            if browser is not None:
                await self._safe_close_browser(browser)

    def _build_search_query(self, tracking_no: str) -> str:
        """默认只查询单号；仅当显式配置后才追加搜索后缀。"""

        suffix = self.settings.search_suffix.strip()
        if not suffix:
            return tracking_no
        return f"{tracking_no} {suffix}"

    async def _wait_until_page_stable(self, page, tracking_no: str) -> str:
        """轮询页面正文，等待文本基本稳定或命中物流内容。"""

        deadline = time.monotonic() + max(self.settings.settle_timeout_ms, 1000) / 1000
        poll_interval_ms = max(self.settings.settle_poll_interval_ms, 200)
        stable_rounds_required = max(self.settings.stable_rounds_required, 1)

        best_text = ""
        best_score = -1
        last_signature = None
        stable_rounds = 0
        rounds = 0

        while time.monotonic() < deadline:
            rounds += 1
            text = await self._safe_read_text(page, default=best_text)
            score = self._score_page_text(text, tracking_no)
            signature = self._make_text_signature(text)

            if score > best_score or (score == best_score and len(text) > len(best_text)):
                best_text = text
                best_score = score

            if signature and signature == last_signature:
                stable_rounds += 1
            else:
                stable_rounds = 0
                last_signature = signature

            if best_score >= 3 and stable_rounds >= stable_rounds_required:
                self.logger.info(
                    "页面文本已稳定，tracking_no=%s, rounds=%s, score=%s, length=%s",
                    tracking_no,
                    rounds,
                    best_score,
                    len(best_text),
                )
                return best_text

            await page.wait_for_timeout(poll_interval_ms)

        self.logger.info(
            "页面等待超时，返回当前最佳文本，tracking_no=%s, rounds=%s, score=%s, length=%s",
            tracking_no,
            rounds,
            best_score,
            len(best_text),
        )
        return best_text or await self._safe_read_text(page, default="")

    def _score_page_text(self, text: str, tracking_no: str) -> int:
        """根据文本特征粗略判断页面是否已经加载出物流相关内容。"""

        if not text.strip():
            return 0

        score = 0
        lowered_text = text.lower()
        if tracking_no.lower() in lowered_text:
            score += 1

        keyword_hits = sum(1 for keyword in TRACKING_READY_KEYWORDS if keyword in text)
        score += min(keyword_hits, 4)

        if len(text) >= 200:
            score += 1

        return score

    def _make_text_signature(self, text: str) -> str:
        """构造用于比较页面是否继续变化的轻量签名。"""

        compact = "".join(text.split())
        if not compact:
            return ""
        if len(compact) <= 400:
            return compact
        return compact[:200] + compact[-200:]

    async def _safe_read_text(self, page, default: str) -> str:
        try:
            return await page.locator("body").inner_text(timeout=max(1500, self.settings.timeout_ms // 2))
        except Exception:
            return default

    async def _safe_title(self, page, default: str) -> str:
        try:
            return await page.title()
        except Exception:
            return default

    async def _safe_screenshot(self, page) -> Optional[bytes]:
        try:
            return await page.screenshot(full_page=True)
        except Exception:
            return None

    async def _safe_close_context(self, context) -> None:
        try:
            await context.close()
        except TargetClosedError:
            self.logger.debug("BrowserContext 已提前关闭，忽略清理异常。")
        except Exception as exc:
            self.logger.debug("关闭 BrowserContext 时出现异常：%s", exc)

    async def _safe_close_browser(self, browser) -> None:
        try:
            await browser.close()
        except TargetClosedError:
            self.logger.debug("Browser 已提前关闭，忽略清理异常。")
        except Exception as exc:
            self.logger.debug("关闭 Browser 时出现异常：%s", exc)
