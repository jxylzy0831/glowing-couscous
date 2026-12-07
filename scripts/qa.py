"""Check the final direct-reading breeze page in Chromium."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / '.qa'
PREVIEWS = ROOT / '预览图'
OUT.mkdir(exist_ok=True)
PREVIEWS.mkdir(exist_ok=True)
URL = 'http://127.0.0.1:5173/'
results = []


def check(value, label):
    if not value:
        raise AssertionError(label)
    results.append(label)


def fits(page):
    return page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=['--autoplay-policy=user-gesture-required'])
    context = browser.new_context(viewport={'width': 430, 'height': 932}, reduced_motion='reduce')
    page = context.new_page()
    errors, failed = [], []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('response', lambda r: failed.append((r.status, r.url)) if r.status >= 400 else None)
    response = page.goto(URL)
    check(response.status == 200, 'Final page serves successfully')
    check(page.locator('body').get_attribute('data-theme') == 'breeze', 'Selected breeze theme opens by default')
    check(page.locator('#gallery-view, .letter-cover, #begin-reading').count() == 0, 'No style chooser or opening screen')
    check(page.locator('.reader-toolbar, .heading-kicker, .heading-sprig, .letter-meta, .letter-ending, .player-info, .reading-percent').count() == 0, 'No branding, statistics, demo footer or expanded player')
    check(page.locator('#letter-body').is_visible(), 'Letter body is immediately visible')
    first = page.locator('#letter-body > p:first-child').bounding_box()
    check(64 < first['y'] < 500, 'Letter begins on the first mobile screen without a click')
    check(page.locator('#letter-body > p').count() == page.evaluate('window.LETTER_CONTENT.opening.length'), 'Full supplied letter remains intact')
    check(page.locator('#background-music').evaluate('(a) => a.paused'), 'Required-gesture browser falls back after blocked autoplay')
    check(page.locator('#music-toggle').is_enabled(), 'Requested song is ready to play')
    check(page.locator('#track-title').inner_text() == '少年维特的烦恼', 'Correct song is shown')
    page.screenshot(path=str(PREVIEWS / '风经过时-直接读信.png'))

    for width in [360, 375, 393, 412, 430, 440, 768, 1440]:
        page.set_viewport_size({'width': width, 'height': 932})
        page.goto(URL)
        check(fits(page), f'Letter fits {width}px')
        check(page.locator('#letter-body > p:first-child').bounding_box()['y'] < 500, f'Direct reading on first screen at {width}px')
        page.locator('#settings-toggle').click()
        page.locator('[data-font="22"]').click()
        page.locator('#settings-close').click()
        check(page.locator('#letter-body').evaluate('(el) => getComputedStyle(el).fontSize') == '22px', f'Large font works at {width}px')
        check(fits(page), f'Largest font fits {width}px')
        page.locator('#settings-toggle').click()
        page.locator('[data-font="18"]').click()
        page.keyboard.press('Escape')

    page.set_viewport_size({'width': 1440, 'height': 1000})
    page.goto(URL)
    page.screenshot(path=str(PREVIEWS / '风经过时-电脑.png'))
    page.set_viewport_size({'width': 430, 'height': 932})
    if not page.locator('#background-music').evaluate('(a) => a.paused'):
        page.locator('#music-toggle').click()
    page.locator('#music-toggle').click()
    page.wait_for_function('!document.getElementById("background-music").paused && document.getElementById("background-music").currentTime > 0', timeout=20000)
    duration = page.locator('#background-music').evaluate('(a) => a.duration')
    check(270 < duration < 280, f'Actual MP3 decodes and plays ({duration:.2f}s)')
    check(page.locator('#background-music').evaluate('(a) => a.currentSrc.endsWith("shao-nian-wei-te-de-fan-nao.mp3")'), 'Player uses the converted requested song')
    check(page.locator('#music-toggle').get_attribute('aria-pressed') == 'true', 'Player shows actual playback state')
    page.locator('#music-toggle').click()
    check(page.locator('#background-music').evaluate('(a) => a.paused'), 'Pause button pauses the song')
    page.locator('#settings-toggle').click()
    page.locator('#music-volume').fill('50')
    check(page.locator('#background-music').evaluate('(a) => a.volume') == 0.5, 'Volume adjustment works')
    page.keyboard.press('Escape')
    check(page.locator('#settings-layer').is_hidden(), 'Keyboard closes reading settings')
    page.locator('#music-toggle').click()
    page.locator('#background-music').evaluate('(a) => { a.currentTime = a.duration - 0.25; }')
    page.wait_for_function('document.getElementById("background-music").currentTime < 2', timeout=10000)
    check(not page.locator('#background-music').evaluate('(a) => a.paused'), 'Song loops at its actual end')
    page.locator('#music-toggle').click()

    page.evaluate('scrollTo(0, document.documentElement.scrollHeight * 0.4)')
    position = page.evaluate('scrollY')
    page.locator('#settings-toggle').click()
    page.locator('#settings-close').click()
    check(abs(page.evaluate('scrollY') - position) < 2, 'Closing settings preserves reading position')
    page.evaluate("""() => {
      const long = document.createElement('p');
      long.textContent = '长信排版测试LongLetterTest'.repeat(1000);
      document.getElementById('letter-body').insertBefore(long, document.querySelector('.letter-signoff'));
    }""")
    check(fits(page), '10k+ characters do not overflow')
    page.evaluate('scrollTo(0, document.documentElement.scrollHeight)')
    check(0 < page.locator('#letter-signature').bounding_box()['y'] < 932, 'Actual letter ending remains reachable')
    page.locator('#settings-toggle').click()
    page.locator('#read-again').click()
    page.wait_for_function('scrollY === 0')
    check(page.locator('#settings-layer').is_hidden(), 'Return-to-top closes settings and returns to the beginning')

    page.goto(URL + '#letter/night')
    check(page.locator('body').get_attribute('data-theme') == 'breeze', 'Legacy links still use the selected breeze theme')
    page.goto((ROOT / 'index.html').as_uri())
    check(page.locator('#letter-body > p').count() == page.evaluate('window.LETTER_CONTENT.opening.length'), 'Double-click opens the complete letter')
    if page.locator('#background-music').evaluate('(a) => a.paused'):
        page.locator('#music-toggle').click()
    page.wait_for_function('!document.getElementById("background-music").paused && document.getElementById("background-music").currentTime > 0', timeout=20000)
    check(True, 'Converted MP3 plays from the local file URL')
    page.locator('#music-toggle').click()

    ios = browser.new_context(viewport={'width': 440, 'height': 956}, is_mobile=True, has_touch=True, device_scale_factor=2, user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 MicroMessenger/8.0', reduced_motion='reduce')
    iphone = ios.new_page()
    iphone.goto(URL)
    check(iphone.locator('#letter-body > p:first-child').bounding_box()['y'] < 500, 'Mobile WeChat UA opens directly on the letter')
    iphone.locator('#settings-toggle').click()
    check(iphone.locator('#music-volume').is_hidden(), 'iOS volume uses native hardware keys')
    iphone.locator('[data-font="22"]').click()
    iphone.locator('#settings-close').click()
    check(fits(iphone), 'Largest font fits the mobile touch viewport')
    if iphone.locator('#background-music').evaluate('(a) => a.paused'):
        iphone.locator('#music-toggle').click()
    iphone.wait_for_function('!document.getElementById("background-music").paused && document.getElementById("background-music").currentTime > 0', timeout=20000)
    check(True, 'MP3 plays on a mobile touch viewport after tapping')
    ios.close()
    check(not errors, 'No JavaScript errors')
    check(not failed, 'No failed page or asset responses')
    context.close()
    browser.close()

report = {'checks': results, 'mp3_duration': duration, 'errors': errors, 'failed_responses': failed, 'engine': 'Chromium; mobile UA emulation is not physical WeChat/WebKit verification'}
(OUT / 'final-results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(f'PASS: {len(results)} browser checks. MP3 duration {duration:.2f}s.')
