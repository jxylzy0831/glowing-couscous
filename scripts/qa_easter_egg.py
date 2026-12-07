"""Verify supplied copy, every address, signature reveal and real mobile interaction."""
import json
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / '.qa'
PREVIEWS = ROOT / '预览图'
OUT.mkdir(exist_ok=True)
PREVIEWS.mkdir(exist_ok=True)
parts = (ROOT / 'scripts/fixtures/letter-original.txt').read_text(encoding='utf-8').split('\n\n')
normalize = lambda text: re.sub(r'玖玖(?:老师)*', '玖玖老师', text)
expected_names = sum(text.count('玖玖') for text in parts)
final_signature = '你在江阴最好的朋友\nmona'
checks = []


def check(value, message):
    if not value:
        raise AssertionError(message)
    checks.append(message)


def fits(page):
    return page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=['--autoplay-policy=no-user-gesture-required'])
    context = browser.new_context(viewport={'width': 430, 'height': 932}, is_mobile=True, has_touch=True)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.add_init_script('''
      window.visibleWordDraws = 0;
      window.visibleParticleDraws = 0;
      const drawText = CanvasRenderingContext2D.prototype.fillText;
      const drawPixel = CanvasRenderingContext2D.prototype.fillRect;
      CanvasRenderingContext2D.prototype.fillText = function () {
        if (this.canvas.classList.contains('word-explosion')) window.visibleWordDraws++;
        return drawText.apply(this, arguments);
      };
      CanvasRenderingContext2D.prototype.fillRect = function () {
        if (this.canvas.classList.contains('word-explosion')) window.visibleParticleDraws++;
        return drawPixel.apply(this, arguments);
      };
    ''')
    page.goto((ROOT / 'index.html').as_uri())
    check(page.locator('#letter-title').text_content() == normalize(parts[0]), 'Exact supplied title and one teacher suffix')
    check(page.locator('#letter-body > p').all_text_contents() == [normalize(text) for text in parts[1:-1]], f'All {len(parts)-2} paragraphs match supplied text except requested address normalization')
    check(page.locator('#letter-signature').text_content() == parts[-1], 'Original two-line signature is preserved')
    check(page.locator('.recipient-name').count() == expected_names, f'Every address is marked ({expected_names} occurrences)')
    check(page.locator('.teacher-suffix').all_text_contents() == ['老师'] * expected_names, 'Every address initially has exactly one teacher suffix')
    check('玖玖老师老师' not in page.locator('#reader-main').text_content(), 'Already respectful title does not gain a duplicate suffix')
    check(page.locator('.letter-chapter, .letter-salutation, .letter-postscript').count() == 0, 'No sample chapters, greeting or postscript are added')
    page.wait_for_function('!document.getElementById("background-music").paused && document.getElementById("background-music").currentTime > 0', timeout=20000)
    page.screenshot(path=str(PREVIEWS / '玖玖老师-信件开头.png'))

    for width in [360, 375, 393, 412, 430, 440, 768, 1440]:
        page.set_viewport_size({'width': width, 'height': 932})
        check(fits(page), f'Unopened letter fits {width}px')
        page.locator('#settings-toggle').click()
        page.locator('[data-font="22"]').click()
        page.locator('#settings-close').click()
        check(fits(page), f'Unopened letter fits largest font at {width}px')
        page.locator('#settings-toggle').click()
        page.locator('[data-font="18"]').click()
        page.locator('#settings-close').click()

    page.set_viewport_size({'width': 430, 'height': 932})
    page.locator('#easter-egg').scroll_into_view_if_needed()
    page.screenshot(path=str(PREVIEWS / '彩蛋-点击前.png'))
    audio_before = page.locator('#background-music').evaluate('(a) => a.currentTime')
    page.locator('#easter-egg').tap()
    check(page.locator('#easter-egg').is_disabled(), 'Repeated taps are disabled immediately')
    check(page.locator('#reader-main').get_attribute('data-easter-egg') == 'exploding', 'Tap starts the explosion state')
    check(page.locator('canvas.word-explosion').count() == 1, 'Word particles render in a noninteractive overlay')
    check(int(page.locator('canvas.word-explosion').get_attribute('data-particle-count')) > 100, 'Visible text strokes break into hundreds of fine particles')
    check(page.locator('.teacher-suffix').first.evaluate('(el) => getComputedStyle(el).visibility') == 'hidden', 'Original glyphs are replaced by their sampled ink particles')
    page.wait_for_timeout(130)
    check(page.evaluate('window.visibleParticleDraws > 100 && window.visibleWordDraws === 0'), 'Actual animation draws particle fragments without floating whole characters')
    page.screenshot(path=str(PREVIEWS / '彩蛋-爆炸中.png'))
    page.wait_for_function('document.getElementById("reader-main").dataset.easterEgg === "opened"')
    check(page.locator('.teacher-suffix').count() == 0, 'All respectful address suffixes disappear, including offscreen ones')
    check(page.locator('.recipient-name').all_text_contents() == ['玖玖'] * expected_names, 'Every recipient name becomes 玖玖')
    check(page.locator('#letter-title').text_content() == parts[0].replace('老师', ''), 'Title also changes to 玖玖')
    check(page.locator('#letter-body > p').all_text_contents() == [normalize(text).replace('玖玖老师', '玖玖') for text in parts[1:-1]], 'Only requested suffixes change; every other paragraph stays exact')
    expected_generic_teachers = ''.join(normalize(text).replace('玖玖老师', '') for text in parts[1:-1]).count('老师')
    check(page.locator('#letter-body').text_content().count('老师') == expected_generic_teachers, 'Ordinary teacher references are preserved')
    check(page.locator('#letter-signature').text_content() == final_signature, 'Signature changes to the exact requested phrase with no duplicated mona')
    check(page.locator('#easter-egg').is_hidden(), 'Opened button disappears')
    check(page.evaluate('document.activeElement.id') == 'letter-signature', 'Keyboard focus moves to the revealed signature without a page jump')
    check(page.locator('#background-music').evaluate('(a) => !a.paused && a.currentTime >= ' + str(audio_before)), 'Music continues through the reveal')
    page.screenshot(path=str(PREVIEWS / '彩蛋-朋友署名.png'))
    for width in [360, 412, 430, 440, 1440]:
        page.set_viewport_size({'width': width, 'height': 932})
        check(fits(page), f'Revealed letter fits {width}px')
    page.set_viewport_size({'width': 430, 'height': 932})
    page.evaluate('scrollTo(0, 0)')
    page.screenshot(path=str(PREVIEWS / '彩蛋-称呼变化.png'))
    page.wait_for_function('document.querySelector("canvas.word-explosion") === null')
    check(True, 'Particle overlay cleans itself up')
    page.reload()
    check(page.locator('.teacher-suffix').count() == expected_names and page.locator('#easter-egg').is_visible(), 'Reload resets the surprise for another visit')
    check(page.locator('#letter-signature').text_content() == parts[-1], 'Reload restores the original signature')
    check(not errors, 'No JavaScript errors during animated interaction')
    context.close()

    reduced = browser.new_context(viewport={'width': 360, 'height': 800}, reduced_motion='reduce')
    page = reduced.new_page()
    page.goto((ROOT / 'index.html').as_uri())
    page.locator('#easter-egg').click()
    check(page.locator('#reader-main').get_attribute('data-easter-egg') == 'opened', 'Reduced-motion mode reveals immediately')
    check(page.locator('canvas').count() == 0 and page.locator('.teacher-suffix').count() == 0, 'Reduced-motion mode has no particles or leftover suffixes')
    check(page.locator('#letter-signature').text_content() == final_signature, 'Reduced-motion signature remains correct')
    reduced.close()

    fallback = browser.new_context()
    page = fallback.new_page()
    page.add_init_script('HTMLCanvasElement.prototype.getContext = function () { return null; };')
    page.goto((ROOT / 'index.html').as_uri())
    page.locator('#easter-egg').click()
    page.wait_for_function('document.getElementById("reader-main").dataset.easterEgg === "opened"')
    check(page.locator('.teacher-suffix').count() == 0 and page.locator('#letter-signature').text_content() == final_signature, 'Reveal still works if Canvas is unavailable')
    fallback.close()
    browser.close()

(OUT / 'easter-egg-results.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding='utf-8')
print(f'PASS: {len(checks)} letter and easter-egg checks; {expected_names} addresses, {len(parts)-2} exact paragraphs.')
