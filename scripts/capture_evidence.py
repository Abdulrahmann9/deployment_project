"""Capture real browser views of the running demonstration stack."""
import json
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
from verify_stack import grafana_password

out = Path('evidence')
out.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch()
    context = browser.new_context(viewport={"width": 1440, "height": 960}, device_scale_factor=1)
    page = context.new_page()
    page.goto('http://localhost:8000')
    page.get_by_label('What needs doing?').fill('Review deployment evidence')
    page.get_by_role('button', name='Add task', exact=True).click()
    page.get_by_text('Task added.', exact=True).wait_for()
    page.screenshot(path=str(out/'application.png'), full_page=True)
    page.goto('http://localhost:8000/health')
    page.screenshot(path=str(out/'health.png'))
    page.goto('http://localhost:9090/targets')
    page.wait_for_timeout(5000)
    page.screenshot(path=str(out/'prometheus.png'), full_page=True)
    response = context.request.post('http://localhost:3000/login', data={"user":"admin", "password":grafana_password()})
    assert response.ok, 'Grafana sign-in failed'
    page.goto('http://localhost:3000/d/task-tracker?from=now-5m&to=now')
    page.wait_for_timeout(10000)
    page.screenshot(path=str(out/'grafana.png'), full_page=True)
    page.goto('https://github.com/Abdulrahmann9/deployment_project/actions/runs/50305882690')
    page.wait_for_timeout(3000)
    page.screenshot(path=str(out/'pipeline.png'), full_page=True)
    browser.close()
logs = subprocess.run(['docker','compose','logs','--no-color','app'], capture_output=True, text=True, check=True)
(out/'application.log').write_text(logs.stdout, encoding='utf-8')
