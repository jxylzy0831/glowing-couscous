"""Exercise actual allowed/blocked autoplay and late WeChat readiness events."""
import json
import subprocess
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
(ROOT / '.qa').mkdir(exist_ok=True)
URL = 'http://127.0.0.1:5173/'
results = []
owned_server = None


def check(value, message):
    if not value:
        raise AssertionError(message)
    results.append(message)


def await_music(page):
    page.wait_for_function('!document.getElementById("background-music").paused && document.getElementById("background-music").currentTime > 0', timeout=20000)


try:
    try:
        urllib.request.urlopen(URL, timeout=2).close()
    except OSError:
        owned_server = subprocess.Popen(['node', 'scripts/serve.mjs'], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        owned_server.stdout.readline()
        urllib.request.urlopen(URL, timeout=3).close()

    with sync_playwright() as p:
        allowed = p.chromium.launch(headless=True, args=['--autoplay-policy=no-user-gesture-required'])
        page = allowed.new_page(viewport={'width': 430, 'height': 932})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(URL)
        await_music(page)
        check(True, 'Allowed browser plays the actual MP3 without any interaction')
        check(page.locator('#background-music').evaluate('(a) => !a.muted && a.volume > 0'), 'Automatic playback is audible')
        check(page.locator('#music-toggle').get_attribute('aria-pressed') == 'true', 'Player reflects successful autoplay')
        check(page.locator('#letter-body > p:first-child').bounding_box()['y'] < 500, 'Autoplay preserves immediate reading on the first screen')
        page.locator('#music-toggle').click()
        check(page.locator('#background-music').evaluate('(a) => a.paused'), 'User can pause automatic playback')
        page.evaluate('document.dispatchEvent(new Event("WeixinJSBridgeReady")); window.dispatchEvent(new Event("load"));')
        page.locator('#letter-body > p:first-child').click()
        page.wait_for_timeout(250)
        check(page.locator('#background-music').evaluate('(a) => a.paused'), 'Late readiness and later touches do not undo a manual pause')
        page.locator('#music-toggle').click()
        await_music(page)
        page.evaluate('window.dispatchEvent(new Event("pagehide")); document.dispatchEvent(new Event("WeixinJSBridgeReady"));')
        check(page.locator('#background-music').evaluate('(a) => a.paused'), 'Page exit cancels automatic retries')
        check(not errors, 'No JavaScript errors with autoplay allowed')
        page.close()
        page = allowed.new_page()
        page.add_init_script('''
          window.testInitiallyHidden = true;
          Object.defineProperty(document, 'hidden', {configurable:true, get:()=>window.testInitiallyHidden});
        ''')
        page.goto(URL)
        check(page.locator('#background-music').evaluate('(audio) => audio.paused'), 'Initially hidden page waits before starting audio')
        page.evaluate('window.testInitiallyHidden=false; document.dispatchEvent(new Event("visibilitychange"));')
        await_music(page)
        check(True, 'Initially hidden page retries and plays when first shown')
        page.locator('#music-toggle').click()
        page.evaluate('window.testInitiallyHidden=true; document.dispatchEvent(new Event("visibilitychange")); window.testInitiallyHidden=false; document.dispatchEvent(new Event("visibilitychange"));')
        check(page.locator('#background-music').evaluate('(audio) => audio.paused'), 'Visibility retries do not undo manual pause')
        allowed.close()

        blocked = p.chromium.launch(headless=True, args=['--autoplay-policy=user-gesture-required'])
        page = blocked.new_page(viewport={'width': 440, 'height': 956}, is_mobile=True, has_touch=True)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.add_init_script('''
          window.playAttempts = 0;
          const originalPlay = HTMLMediaElement.prototype.play;
          HTMLMediaElement.prototype.play = function () {
            window.playAttempts++;
            return originalPlay.apply(this, arguments);
          };
        ''')
        page.goto(URL)
        page.wait_for_function('document.getElementById("music-status").textContent.includes("轻触页面播放")')
        check(page.locator('#background-music').evaluate('(a) => a.paused'), 'Blocked browser keeps a usable silent fallback')
        check(page.locator('#toast').is_hidden(), 'Normal autoplay rejection does not show an error popup')
        check(page.locator('#music-toggle').is_enabled(), 'Manual playback remains available after autoplay is rejected')
        before = page.evaluate('window.playAttempts')
        page.evaluate('document.dispatchEvent(new Event("WeixinJSBridgeReady"))')
        page.wait_for_function('window.playAttempts > ' + str(before))
        check(True, 'WeChat bridge readiness makes another real playback attempt')
        check(page.locator('#letter-body > p:first-child').bounding_box()['y'] < 500, 'Blocked autoplay does not obstruct reading')
        page.locator('#letter-body > p:first-child').tap()
        await_music(page)
        check(True, 'First trusted touch starts actual MP3 playback when autoplay is blocked')
        page.locator('#music-toggle').tap()
        page.evaluate('document.dispatchEvent(new Event("WeixinJSBridgeReady"))')
        page.locator('#letter-body > p:first-child').tap()
        check(page.locator('#background-music').evaluate('(a) => a.paused'), 'Fallback listeners are removed after pause')
        check(not errors, 'No JavaScript errors with autoplay blocked')
        blocked.close()

    (ROOT / '.qa/autoplay-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'PASS: {len(results)} autoplay checks (actual MP3; allowed and blocked policies).')
finally:
    if owned_server:
        owned_server.terminate()
        owned_server.wait(timeout=5)
