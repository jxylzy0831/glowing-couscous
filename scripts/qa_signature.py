"""Exercise the eraser pass and slow fade, rather than only its final text."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / '.qa'
OUT.mkdir(exist_ok=True)
PREVIEWS = ROOT / '预览图'
PREVIEWS.mkdir(exist_ok=True)
checks = []


def check(value, label):
    if not value:
        raise AssertionError(label)
    checks.append(label)


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=['--autoplay-policy=no-user-gesture-required'])
    page = browser.new_page(viewport={'width': 430, 'height': 932}, is_mobile=True, has_touch=True)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto((ROOT / 'index.html').as_uri())
    original = page.locator('#letter-signature').text_content()
    before = page.locator('#letter-signature').bounding_box()
    author_offset = page.locator('#signature-author').bounding_box()['y'] - before['y']
    page.evaluate('window.originalAuthor = document.getElementById("signature-author")')
    page.locator('#easter-egg').tap()
    check(page.locator('#letter-signature').get_attribute('data-signature-stage') == 'waiting', 'Signature waits while the name particles explode')
    check(page.locator('.signature-eraser').count() == 0, 'Eraser does not overlap the explosion')
    page.wait_for_function('document.getElementById("letter-signature").dataset.signatureStage === "erasing"', timeout=4000)
    check(page.locator('canvas.word-explosion').count() == 0 and page.locator('.teacher-suffix').count() == 0, 'Particles finish before signature rubbing begins')
    check(page.locator('.signature-eraser').count() == 1, 'A visible eraser tool is created')
    check(page.locator('.signature-ink-line').all_text_contents() == [original.split('\n')[0]], 'Only the first signature line participates in rubbing')
    check(page.locator('#signature-author').text_content() == 'mona', 'Author stays present during rubbing')
    initial_position = page.locator('.signature-eraser').evaluate('(tool) => tool.style.transform')
    page.wait_for_timeout(450)
    first_mask = page.locator('.signature-ink-line').first.evaluate('(line) => line.style.maskImage || line.style.webkitMaskImage || line.style.clipPath')
    first_position = page.locator('.signature-eraser').evaluate('(tool) => tool.style.transform')
    check(bool(first_mask), 'Only the rubbed part is progressively masked')
    check(page.evaluate('window.originalAuthor === document.getElementById("signature-author")'), 'The same author element is kept throughout erasing')
    check(page.locator('#signature-author').evaluate('(author) => getComputedStyle(author).opacity === "1" && getComputedStyle(author).maskImage === "none"'), 'Author is neither erased nor faded')
    check(page.locator('#letter-signature').text_content() == original, 'Old signature is not replaced early')
    check(page.locator('.signature-replacement').count() == 0, 'New signature waits until erasing is complete')
    check(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), 'Moving eraser does not cause mobile overflow')
    page.screenshot(path=str(PREVIEWS / '署名-橡皮擦拭.png'))
    check(first_position != initial_position, 'Eraser moves naturally across the first line')
    page.wait_for_function('document.getElementById("letter-signature").dataset.signatureStage === "fading"', timeout=6000)
    check(page.locator('.signature-animation-layer').count() == 0, 'Eraser leaves before the new text appears')
    check(page.locator('#letter-signature').text_content() == '你在江阴最好的朋友\nmona', 'First line changes while the separate author line is retained')
    check(page.locator('.signature-replacement').text_content() == '你在江阴最好的朋友', 'Only the requested phrase fades in')
    check(page.evaluate('window.originalAuthor === document.getElementById("signature-author")'), 'The author element is not replaced during the fade')
    check(page.locator('#signature-author').evaluate('(author) => getComputedStyle(author).opacity') == '1', 'Author remains fully visible while the message fades in')
    page.wait_for_timeout(260)
    opacity = page.locator('.signature-replacement').evaluate('(text) => Number(getComputedStyle(text).opacity)')
    check(0 < opacity < .8, f'New signature fades in gradually (sample opacity {opacity:.3f})')
    check(page.locator('#reader-main').get_attribute('data-easter-egg') != 'opened', 'The interaction waits for the slow fade')
    page.screenshot(path=str(PREVIEWS / '署名-缓慢淡入.png'))
    page.wait_for_function('document.getElementById("reader-main").dataset.easterEgg === "opened"', timeout=4000)
    check(page.locator('.signature-replacement').evaluate('(text) => Number(getComputedStyle(text).opacity)') == 1, 'Final signature is fully visible')
    check(abs(page.locator('#letter-signature').bounding_box()['height'] - before['height']) < 2, 'Signature area preserves its height to avoid jumping')
    final_offset = page.locator('#signature-author').bounding_box()['y'] - page.locator('#letter-signature').bounding_box()['y']
    check(abs(final_offset - author_offset) < 1, 'Author remains at the same position below the message')
    check(page.locator('.teacher-suffix').count() == 0, 'Name particle transformation also completes')
    check(page.locator('#background-music').evaluate('(audio) => !audio.paused && audio.currentTime > 0'), 'Music keeps playing through rubbing and fading')
    check(page.locator('.signature-animation-layer, .word-explosion').count() == 0, 'All animation overlays are cleaned up')
    check(not errors, 'No browser errors during the sequence')
    page.screenshot(path=str(PREVIEWS / '署名-擦除完成.png'))
    page.close()

    page = browser.new_page(viewport={'width': 360, 'height': 800})
    page.goto((ROOT / 'index.html').as_uri())
    page.locator('#settings-toggle').click()
    page.locator('[data-font="22"]').click()
    page.locator('#settings-close').click()
    page.locator('#easter-egg').click()
    page.wait_for_timeout(500)
    check(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), 'Largest font erases without overflow on a narrow phone')
    page.wait_for_function('document.getElementById("letter-signature").dataset.signatureStage === "fading"', timeout=6000)
    page.set_viewport_size({'width': 412, 'height': 900})
    page.wait_for_function('document.getElementById("reader-main").dataset.easterEgg === "opened"')
    check(page.locator('#letter-signature').text_content() == '你在江阴最好的朋友\nmona', 'Viewport changes finish safely with the separate author line')
    check(page.locator('.signature-animation-layer').count() == 0, 'Viewport changes leave no detached eraser')
    browser.close()

(OUT / 'signature-results.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding='utf-8')
print(f'PASS: {len(checks)} eraser and fade checks.')
