import os
import re
import time
import requests
from playwright.sync_api import sync_playwright

WEBAPP_URL = os.environ["SHEET_WEBAPP_URL"]

# 1. Fetch pending B/Ls from your Google Sheet Web App
response = requests.get(WEBAPP_URL, timeout=30)
pending_list = response.json()

def parse_eta_from_text(text):
    # Look for YYYY-MM-DD
    match_iso = re.search(r'\b(202[5-9]-\d{2}-\d{2})\b', text)
    if match_iso:
        return match_iso.group(1)
    # Look for DD-MMM-YYYY or DD MMM YYYY (e.g. 24 DEC 2026)
    match_mmm = re.search(r'\b(\d{1,2})[\s-](JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)[\s-](202[5-9])\b', text.upper())
    if match_mmm:
        months = {"JAN":"01","FEB":"02","MAR":"03","APR":"04","MAY":"05","JUN":"06","JUL":"07","AUG":"08","SEP":"09","OCT":"10","NOV":"11","DEC":"12"}
        return f"{match_mmm.group(3)}-{months[match_mmm.group(2)]}-{match_mmm.group(1).zfill(2)}"
    return None

def scrape_carrier(page, bl):
    scac = bl[:4]
    try:
        if scac in ["MEDU", "MSCU"]:
            page.goto("https://msc.com", timeout=35000)
            page.wait_for_timeout(3000)
            try:
                page.locator("button:has-text('Accept')").first.click(timeout=2000)
            except:
                pass
            input_box = page.locator("input[type='text']").first
            input_box.fill(bl)
            page.keyboard.press("Enter")
            page.wait_for_timeout(6000)
            body_text = page.inner_text("body")
            return parse_eta_from_text(body_text)

        elif scac == "HLCU":
            page.goto(f"https://hapag-lloyd.com{bl}", timeout=35000)
            page.wait_for_timeout(6000)
            body_text = page.inner_text("body")
            return parse_eta_from_text(body_text)

        elif scac == "COSU":
            page.goto(f"https://coscoshipping.com{bl}", timeout=35000)
            page.wait_for_timeout(6000)
            body_text = page.inner_text("body")
            return parse_eta_from_text(body_text)
    except Exception:
        return None
    return None

updates = []
if pending_list:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36")
        page = context.new_page()

        for item in pending_list:
            eta = scrape_carrier(page, item["bl"])
            if eta:
                updates.append({"row": item["row"], "eta": eta})
            time.sleep(2)

        browser.close()

# 2. Send found ETAs back to Google Sheet
if updates:
    requests.post(WEBAPP_URL, json=updates, timeout=30)
