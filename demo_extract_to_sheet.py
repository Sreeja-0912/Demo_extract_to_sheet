from flask import Flask, request
from twilio.twiml.messaging_response import MessagingResponse
import datetime
import re
import phonenumbers
import gspread
import os,json
from oauth2client.service_account import ServiceAccountCredentials


SCOPES = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
if os.getenv("GOOGLE_CRED_JSON"):
    with open("service_account.json", "w") as f:
        f.write(os.getenv("GOOGLE_CRED_JSON"))

creds = ServiceAccountCredentials.from_json_keyfile_name("service_account.json", SCOPES)
gc = gspread.authorize(creds)

SPREADSHEET_ID = "16HL1kHsnNjevBHVPqy6rFIix0TyGWhYPxg4IVD7wkEA"
sheet = gc.open_by_key(SPREADSHEET_ID).sheet1

if not sheet.get_all_values():
    sheet.append_row(["Timestamp", "Name", "Email", "Phone", "Source", "RawText"])


def extract_name(text):
    
    match = re.search(r"(?i)\bname\s*[:\-]\s*([A-Za-z][A-Za-z ]+)", text)
    if match:
        name = match.group(1).strip().split('\n')[0]
        return name.title()

   
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for ln in lines:
        if 2 <= len(ln.split()) <= 4 and ln.replace(" ", "").isalpha():
            if not re.search(r"email|phone|contact|www|http", ln, re.I):
                words = ln.split()
                if all(w[0].isupper() for w in words):
                    return ln.title()
    return None



def extract_email(text):
    match = re.search(r"(?i)\bemail\s*[:\-]?\s*([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)", text)
    if match:
        return match.group(1).strip()
    match = re.search(r"([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)", text)
    return match.group(1) if match else None


def extract_phone(text):
    
    match = re.search(r"(?i)\b(?:phone|mobile|contact)\s*[:\-]?\s*(\+?\d[\d\s().-]{6,}\d)", text)
    if match:
        cand = re.sub(r"[^\d+]", "", match.group(1))
        if not cand.startswith("+"):
            cand = "+91" + cand  # Default country code for India
        try:
            parsed = phonenumbers.parse(cand, None)
            if phonenumbers.is_possible_number(parsed):
                return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
        except:
            pass

    # Fallback — look for any 10+ digit number
    candidates = re.findall(r"(\+?\d[\d\s().-]{6,}\d)", text)
    for cand in candidates:
        cand = re.sub(r"[^\d+]", "", cand)
        if not cand.startswith("+"):
            cand = "+91" + cand
        try:
            parsed = phonenumbers.parse(cand, None)
            if phonenumbers.is_possible_number(parsed):
                return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
        except:
            continue
    return None


def process_text(text, source="whatsapp"):
    name = extract_name(text)
    email = extract_email(text)
    phone = extract_phone(text)
    timestamp = datetime.datetime.utcnow().isoformat()

    sheet.append_row([timestamp, name or "", email or "", phone or "", source, text[:2000]])
    print(f"✅ Added to Google Sheet: {name}, {email}, {phone}, {source}")




app = Flask(__name__)

@app.route("/whatsapp", methods=["POST"])
def whatsapp_webhook():
    msg_text = request.form.get("Body", "")
    from_number = request.form.get("From", "")
    print(f"📩 Message received from {from_number}: {msg_text}")
    process_text(msg_text, source=from_number)

    resp = MessagingResponse()
    resp.message("✅ Your message has been saved successfully.")
    return str(resp)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
