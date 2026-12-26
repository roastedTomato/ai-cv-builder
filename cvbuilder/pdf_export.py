"""Isolated Chromium renderer for the shared Vue print surface."""
from __future__ import annotations
import asyncio
import mimetypes
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from .layout import ROOT, snapshot

_GATE = threading.BoundedSemaphore(2)
MAX_PAGES = 30


class PDFExportError(RuntimeError):
    pass


async def render_pdf(data: dict) -> bytes:
    data = snapshot(data.get('resume_content'), data.get('module_order'), data.get('visual_settings'))
    if not _GATE.acquire(blocking=False): raise PDFExportError('导出任务较多，请稍后重试。')
    server = None
    thread = None
    try:
        try:
            from playwright.async_api import async_playwright
        except ImportError as exc:
            raise PDFExportError('PDF 环境未就绪，请安装 Playwright 和 Chromium。') from exc
        static = ROOT / 'web/static'
        if not (static / 'vue/app.js').is_file(): raise PDFExportError('请先构建前端，再导出 PDF。')
        if not all((static / 'fonts' / font).is_file() for font in ('NotoSansSC.ttf','NotoSerifSC.ttf')):
            raise PDFExportError('PDF 中文字体缺失，请安装随应用提供的思源黑体和宋体。')
        token = secrets.token_urlsafe(32)
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args): pass
            def do_GET(self):
                if not secrets.compare_digest(self.headers.get('X-CV-Render', ''), token):
                    self.send_error(403); return
                route = urlsplit(self.path).path
                if route == '/print':
                    body = b'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><link rel="stylesheet" href="/static/vue/style.css"></head><body><div id="root"></div><script src="/static/vue/app.js"></script></body></html>'
                    media = 'text/html; charset=utf-8'
                else:
                    rel = route.removeprefix('/static/')
                    path = (static / rel).resolve()
                    allowed = route.startswith('/static/') and rel.startswith(('vue/','fonts/'))
                    if not allowed or not path.is_relative_to(static.resolve()) or not path.is_file():
                        self.send_error(404); return
                    body = path.read_bytes(); media = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
                self.send_response(200); self.send_header('Content-Type', media); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
        origin = f'http://127.0.0.1:{server.server_port}'
        async with asyncio.timeout(60):
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(headless=True)
                try:
                    context = await browser.new_context(extra_http_headers={'X-CV-Render':token}, service_workers='block')
                    async def restricted(route):
                        url = urlsplit(route.request.url)
                        if url.scheme == 'http' and f'http://{url.netloc}' == origin and (url.path == '/print' or url.path.startswith(('/static/vue/','/static/fonts/'))):
                            await route.continue_()
                        else: await route.abort()
                    await context.route('**/*', restricted)
                    page = await context.new_page()
                    await page.goto(origin + '/print', wait_until='load', timeout=15000)
                    await page.wait_for_function('typeof window.__CV_RENDER__ === "function"', timeout=15000)
                    try:
                        await page.evaluate('(data) => window.__CV_RENDER__(data)', data)
                        await page.wait_for_function('window.__CV_READY__ === true || !!window.__CV_ERROR__', timeout=25000)
                    except Exception as exc:
                        if await page.evaluate('!!window.__CV_ERROR__'):
                            raise PDFExportError('简历字体加载或分页失败，请检查字体和内容后重试。') from exc
                        raise
                    if await page.evaluate('!!window.__CV_ERROR__'):
                        raise PDFExportError('简历字体加载或分页失败，请检查字体和内容后重试。')
                    pages = await page.locator('.resume-page').count()
                    if pages < 1 or pages > MAX_PAGES:
                        raise PDFExportError('简历页数无效或超过 30 页，请缩减内容。')
                    result = await page.pdf(format='A4', print_background=True, prefer_css_page_size=True, tagged=True, margin={'top':'0','right':'0','bottom':'0','left':'0'})
                    if not result.startswith(b'%PDF-') or len(result)<100: raise PDFExportError('PDF 文件生成失败。')
                    return result
                finally:
                    await browser.close()
    except PDFExportError: raise
    except TimeoutError as exc: raise PDFExportError('PDF 导出超时，请稍后重试。') from exc
    except Exception as exc: raise PDFExportError('PDF 环境未就绪或渲染失败，请检查 Chromium 安装。') from exc
    finally:
        if server:
            server.shutdown(); server.server_close()
        if thread: thread.join(timeout=2)
        _GATE.release()
