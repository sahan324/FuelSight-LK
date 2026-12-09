"""Browser smoke test; start app on port 8765 using a disposable database first.
Optional: pip install playwright and install Chromium. Set CHROMIUM_PATH for system Chromium.
"""
import os
from playwright.sync_api import sync_playwright,expect
BASE=os.getenv('FUELSIGHT_TEST_URL','http://127.0.0.1:8765')
with sync_playwright() as p:
    kw={'headless':True,'args':['--no-sandbox']}
    if os.getenv('CHROMIUM_PATH'):kw['executable_path']=os.getenv('CHROMIUM_PATH')
    browser=p.chromium.launch(**kw);page=browser.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
    page.goto(BASE);expect(page.get_by_text('Know before you go.')).to_be_visible(timeout=20000);expect(page.locator('.station-card')).to_have_count(10)
    page.get_by_label('Search stations').fill('FS01');expect(page.locator('.station-card')).to_have_count(1);page.get_by_label('Search stations').fill('');page.get_by_label('Fuel grade',exact=True).select_option('Petrol 92');expect(page.locator('.grade-line')).to_have_count(10);page.get_by_label('Fuel grade',exact=True).select_option('All grades')
    if os.getenv('FS_SCREENSHOTS'):page.screenshot(path=os.path.join(os.environ['FS_SCREENSHOTS'],'public.png'),full_page=False)
    page.get_by_role('button',name='Research lab').click();expect(page.get_by_text('Experiment 1 · Prediction performance')).to_be_visible();page.get_by_label('Evaluation scenario').select_option('combined');expect(page.get_by_text('XGBoost confusion matrix:',exact=False)).to_be_visible()
    page.get_by_role('button',name='Staff sign in').click();page.get_by_role('button',name='Use operator demo').click();page.get_by_role('button',name='Sign in',exact=True).click();expect(page.get_by_text('Station operations',exact=True).last).to_be_visible();expect(page.get_by_text('Current grade inventory')).to_be_visible();page.get_by_label('Litres (max',exact=False).fill('100');page.get_by_role('button',name='Save stock').click();expect(page.get_by_text('Stock updated successfully.')).to_be_visible();page.get_by_role('button',name='Sign out').click()
    page.get_by_role('button',name='Staff sign in').click();page.get_by_role('button',name='Use admin demo').click();page.get_by_role('button',name='Sign in',exact=True).click();expect(page.get_by_text('AI operations centre')).to_be_visible();expect(page.get_by_text('Replenishment queue')).to_be_visible();page.get_by_role('button',name='Explain',exact=True).first.click();expect(page.get_by_text('Why this prediction?')).to_be_visible();expect(page.locator('.big-risk')).to_be_visible();
    if os.getenv('FS_SCREENSHOTS'):page.screenshot(path=os.path.join(os.environ['FS_SCREENSHOTS'],'explain.png'),full_page=False)
    page.get_by_role('button',name='Close',exact=True).click();
    if os.getenv('FS_SCREENSHOTS'):page.screenshot(path=os.path.join(os.environ['FS_SCREENSHOTS'],'admin.png'),full_page=False)
    page.get_by_role('button',name='Sign out').click();page.set_viewport_size({'width':390,'height':844});expect(page.get_by_text('Know before you go.')).to_be_visible();assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth');
    assert not errors,errors;browser.close();print('Browser smoke test passed: public search, filters, research, operator login/update, admin login/SHAP, logout and mobile width. No uncaught JavaScript errors.')
