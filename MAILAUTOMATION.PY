import os
import re
import json
import asyncio
import base64
import requests
import gspread
import sys
from datetime import datetime
from telethon import TelegramClient
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from googleapiclient.errors import HttpError
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from dotenv import load_dotenv

# ===============================
# 1️⃣ LOAD ENVIRONMENT VARIABLES
# ===============================
load_dotenv()

# --- Essential Telegram & Google API Config ---
API_ID = os.getenv("API_ID")
API_HASH = os.getenv("API_HASH")
SPREADSHEET_ID = os.getenv("SPREADSHEET_ID")
GROUP_NAME = os.getenv("GROUP_NAME") # The exact name of the Telegram group to monitor

# --- File Paths & Session Config ---
TELEGRAM_SESSION_NAME = os.getenv("TELEGRAM_SESSION_NAME", "job_session")
GMAIL_TOKEN_PATH = os.getenv("GMAIL_TOKEN_PATH", "token.json")
GSHEETS_CREDS_PATH = os.getenv("GSHEETS_CREDS_PATH", "credentials.json")
RESUME_PATH = os.getenv("RESUME_PATH", "resume.pdf")

# --- Google Sheets Config ---
GSHEETS_SHEET_NAME = os.getenv("GSHEETS_SHEET_NAME", "Sheet1")
GSHEETS_ID_COL_INDEX = int(os.getenv("GSHEETS_ID_COL_INDEX", 9)) # Column index (1-based) for storing message IDs

# --- Application Config ---
REVIEW_MODE = os.getenv("REVIEW_MODE", "True").lower() == "true"
TELEGRAM_MESSAGE_LIMIT = int(os.getenv("TELEGRAM_MESSAGE_LIMIT", 100))

# --- Local LLM Config ---
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")

# --- 🧑‍💼 Personal User Details ---
USER_FULL_NAME = os.getenv("USER_FULL_NAME")
USER_EMAIL = os.getenv("USER_EMAIL")
USER_PHONE = os.getenv("USER_PHONE") # Optional
USER_LINKEDIN_URL = os.getenv("USER_LINKEDIN_URL") # Optional
USER_GITHUB_URL = os.getenv("USER_GITHUB_URL") # Optional
USER_PROMPT_PERSONA = os.getenv("USER_PROMPT_PERSONA") # e.g., "a skilled Python developer with 3 years of experience in data analysis"

# --- Validation for Required Variables ---
REQUIRED_VARS = [
    "API_ID", "API_HASH", "SPREADSHEET_ID", "GROUP_NAME",
    "USER_FULL_NAME", "USER_EMAIL", "USER_PROMPT_PERSONA"
]

missing_vars = [var for var in REQUIRED_VARS if not locals().get(var)]
if missing_vars:
    print(f"❌ ERROR: Missing required environment variables: {', '.join(missing_vars)}")
    print("Please create a .env file based on .env.example and fill in the values.")
    sys.exit(1)

# --- Dynamic Signature Generation ---
def build_signature():
    signature_lines = ["Best regards,<br>", f"{USER_FULL_NAME}<br>"]
    if USER_EMAIL:
        signature_lines.append(f'📧 <a href="mailto:{USER_EMAIL}">{USER_EMAIL}</a>')
    if USER_PHONE:
        signature_lines.append(f' | 📱 {USER_PHONE}')
    signature_lines.append("<br>")
    if USER_LINKEDIN_URL:
        signature_lines.append(f'🔗 <a href="{USER_LINKEDIN_URL}">LinkedIn</a>')
    if USER_GITHUB_URL:
        signature_lines.append(f' | 💻 <a href="{USER_GITHUB_URL}">GitHub</a>')
    return "".join(signature_lines)

DYNAMIC_SIGNATURE_HTML = build_signature()

# Telegram client
client = TelegramClient(TELEGRAM_SESSION_NAME, API_ID, API_HASH)

# ===============================
# 2️⃣ GMAIL API AUTHENTICATION
# ===============================
def gmail_service():
    """Authenticates with the Gmail API."""
    try:
        creds = Credentials.from_authorized_user_file(GMAIL_TOKEN_PATH, ['https://www.googleapis.com/auth/gmail.compose'])
        return build('gmail', 'v1', credentials=creds)
    except FileNotFoundError:
        print(f"❌ ERROR: Gmail token file '{GMAIL_TOKEN_PATH}' not found.")
        print("Please run the Google API authentication flow to generate it.")
        sys.exit(1)
    except Exception as e:
        print(f"⚠️ Gmail auth error: {e}")
        return None

# ===============================
# 3️⃣ SEND OR DRAFT EMAIL
# ===============================
def send_or_draft_email(to, subject, body, review_mode=True, attachment_path=None):
    """Creates and sends or drafts an email via the Gmail API."""
    try:
        service = gmail_service()
        if not service:
            return

        message = MIMEMultipart()
        message["to"] = to
        message["subject"] = subject
        
        # Ensure newlines in the body are converted to <br> for HTML
        full_body_html = f"{body.replace(chr(10), '<br>')}<br><br>{DYNAMIC_SIGNATURE_HTML}"
        message.attach(MIMEText(full_body_html, "html"))

        if attachment_path and os.path.exists(attachment_path):
            with open(attachment_path, "rb") as f:
                part = MIMEApplication(f.read(), Name=os.path.basename(attachment_path))
            part['Content-Disposition'] = f'attachment; filename="{os.path.basename(attachment_path)}"'
            message.attach(part)
        elif attachment_path:
            print(f"⚠️ Attachment not found at: {attachment_path}. Sending without it.")

        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
        body = {"message": {"raw": raw_message}}

        if review_mode:
            service.users().drafts().create(userId="me", body=body).execute()
            print(f"[DRAFT CREATED] {subject}")
        else:
            service.users().messages().send(userId="me", body={"raw": raw_message}).execute()
            print(f"[SENT] {subject}")

    except HttpError as error:
        print(f"⚠️ Gmail API error: {error}")
    except Exception as e:
        print(f"⚠️ Error in send_or_draft_email: {e}")

# ===============================
# 4️⃣ GOOGLE SHEETS CONNECTION
# ===============================
def append_to_sheets(row, message_id):
    """Appends a row to Google Sheets if the message ID is not already present."""
    try:
        gc = gspread.service_account(filename=GSHEETS_CREDS_PATH)
        sh = gc.open_by_key(SPREADSHEET_ID)
        ws = sh.worksheet(GSHEETS_SHEET_NAME)

        # Check for duplicates
        existing_ids = ws.col_values(GSHEETS_ID_COL_INDEX)
        if str(message_id) in existing_ids:
            print(f"⚠️ Skipping duplicate message ID: {message_id}")
            return

        ws.append_row(row)
        print(f"📄 Saved to Sheets (Pending) - ID: {message_id}")
    except gspread.exceptions.WorksheetNotFound:
         print(f"❌ ERROR: Google Sheet named '{GSHEETS_SHEET_NAME}' not found in Spreadsheet.")
    except FileNotFoundError:
        print(f"❌ ERROR: Google Sheets credentials file '{GSHEETS_CREDS_PATH}' not found.")
    except Exception as e:
        print(f"⚠️ Google Sheets error: {e}")

# ===============================
# 5️⃣ HELPER FUNCTIONS
# ===============================
def is_fresher_post(text):
    """Checks if the post is likely for a fresher."""
    text_upper = text.upper()
    # You can expand this list as needed
    fresher_keywords = ["2025", "2024", "2023", "FRESHER", "GRADUATE TRAINEE"]
    return any(keyword in text_upper for keyword in fresher_keywords)

def extract_email(text):
    """Extracts the first email address found in the text."""
    match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', text)
    return match.group(0) if match else None

def contains_apply_link(text):
    """Checks if the text contains an HTTP link."""
    return "http" in text.lower()

def generate_subject_line(text):
    """
    Extracts the job role from the text and returns a subject line.
    """
    # Try to find 'Role' or 'Position' line
    match = re.search(r"(Role|Position|Profile|Title)\s*[:-]\s*(.+)", text, re.IGNORECASE)
    if match:
        role = match.group(2).strip().split('\n')[0] # Get first line of role
        return f"Application for {role} – {USER_FULL_NAME}"
    
    # Fallback
    return f"Application for Job Opportunity – {USER_FULL_NAME}"

# ===============================
# 6️⃣ LLM EMAIL GENERATION
# ===============================
def generate_email_draft(text):
    """Generates a subject and body for the email using a local LLM."""
    print(f"🧠 Generating tailored email using local {OLLAMA_MODEL}...")

    prompt = f"""
You are {USER_FULL_NAME}, {USER_PROMPT_PERSONA}.
Write a short, professional job application email in **JSON format** with two keys: "subject" and "body".

Requirements:
1. Subject must start with "Application for [Role] – {USER_FULL_NAME}", where [Role] is the job role mentioned in the job post.
2. Body must be **3-5 sentences**, professional, polite, and clearly show interest in the role. Mention relevant skills from the job post.
3. Do NOT include your batch or graduation year (unless it's part of your persona).
4. Start the body with a personalized greeting:
   - automatically extract the recruiter's name from the job post if available
   - else use "Dear Hiring Manager" or "Dear [Company Name] Team"
5. Mention "I have attached my resume for your review."
6. Do NOT include the signature; the script will append it automatically.
7. Avoid unnecessary explanations or extra text.
8. Output strictly in JSON.

Job Post:
{text}

Example output:
{{
  "subject": "Application for Data Analyst – [Your Name]",
  "body": "Dear [Recruiter Name/Hiring Manager],\\n\\nI am excited to apply for the Data Analyst position. With experience in Power BI and SQL, I am confident in my ability to contribute to your analytics team and turn data into actionable insights.\\n\\nI have attached my resume for your review and look forward to the opportunity to discuss my qualifications further."
}}
"""

    try:
        payload = {
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "format": "json", # Request JSON format directly if supported
            "stream": False
        }
        
        full_url = f"{OLLAMA_BASE_URL}/api/generate"
        response = requests.post(full_url, json=payload, timeout=120)

        response.raise_for_status() # Raise an exception for bad status codes

        raw_output = response.json().get("response", "")
        
        # The 'response' field from Ollama with format="json" is often a string *containing* JSON.
        email_data = json.loads(raw_output)

        subject = email_data.get("subject", generate_subject_line(text))
        body = email_data.get("body", "Dear HR Team,\n\nI am writing to express my strong interest in this opportunity. My resume is attached for your review.")

        return subject, body

    except requests.exceptions.ConnectionError:
        print(f"❌ ERROR: Could not connect to Ollama at {OLLAMA_BASE_URL}.")
        print("Please ensure Ollama is running and accessible.")
    except Exception as e:
        print(f"⚠️ LLM generation error: {e}")
    
    # Fallback in case of any error
    return (
        f"Application for Job Opportunity – {USER_FULL_NAME}",
        "Dear HR Team,\n\nI am writing to express my strong interest in this opportunity. My resume is attached for your review."
    )

# ===============================
# 7️⃣ TELEGRAM INTEGRATION
# ===============================

async def get_group_entity(name):
    """Finds the Telegram group entity (like ID) by its exact name."""
    await client.start()
    try:
        async for dialog in client.iter_dialogs():
            if dialog.name == name:
                print(f"✅ Found group '{name}' (ID: {dialog.id})")
                return dialog.entity
    except Exception as e:
        print(f"⚠️ Error listing dialogs: {e}")
    
    print(f"❌ Group '{name}' not found. Check the name and your account.")
    return None

async def process_telegram_messages():
    """Fetches and processes messages from the specified Telegram group."""
    group_entity = await get_group_entity(GROUP_NAME)
    if not group_entity:
        return

    print(f"Checking for new messages in '{GROUP_NAME}'...")
    async for msg in client.iter_messages(group_entity, limit=TELEGRAM_MESSAGE_LIMIT):
        if not msg.message:
            continue
        
        text = msg.message.strip()
        timestamp = msg.date.strftime("%Y-%m-%d %H:%M")

        # Decision Logic
        if contains_apply_link(text):
            # If it has a link, just save it to Sheets for manual review
            row_data = [timestamp, text, "Pending - Link", "", "", "", msg.id]
            append_to_sheets(row_data, msg.id)
            
        elif is_fresher_post(text):
            recruiter_email = extract_email(text)
            if recruiter_email:
                # Fresher post + Email found -> Generate and draft/send
                print(f"Found fresher post with email. Processing Msg ID: {msg.id}")
                subject, body = generate_email_draft(text)
                send_or_draft_email(recruiter_email, subject, body, review_mode=REVIEW_MODE, attachment_path=RESUME_PATH)
                
                # Log to sheets
                status = "Drafted" if REVIEW_MODE else "Sent"
                row_data = [timestamp, text, status, recruiter_email, subject, body.replace(chr(10), " "), msg.id]
                append_to_sheets(row_data, msg.id)
            else:
                # Fresher post but no email -> Log for manual review
                row_data = [timestamp, text, "Pending - No Email", "", "", "", msg.id]
                append_to_sheets(row_data, msg.id)
        else:
            # Not a fresher post, skip
            # print(f"Skipping non-fresher post (Msg ID: {msg.id})")
            pass

# ===============================
# 8️⃣ MAIN EXECUTION
# ===============================
async def main():
    print(f"🚀 Starting Telegram → Gmail automation for '{GROUP_NAME}' using {OLLAMA_MODEL} (local)...")
    print(f"Review Mode: {'ON' if REVIEW_MODE else 'OFF'}")
    
    async with client:
        await process_telegram_messages()
    
    print("✅ Process completed.")

if __name__ == "__main__":
    asyncio.run(main())