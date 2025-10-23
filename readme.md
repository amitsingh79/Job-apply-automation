Here is a complete, end-to-end README.md file for your GitHub repository, based on the script you provided.

-----

# Job Application Automation Bot

[](https://opensource.org/licenses/MIT)

An automated Python script that monitors a Telegram group for job postings, generates personalized cover letters using a local LLM (Ollama), and drafts application emails via the Gmail API, all while logging activity to a Google Sheet.

This tool is designed to save you time by automating the most repetitive parts of the job hunt, letting you focus on reviewing and sending high-quality applications.

## 🚀 Key Features

  * **Telegram Monitoring:** Actively watches a specified Telegram group for new messages.
  * **Intelligent Parsing:**
      * Identifies "fresher-friendly" posts (e.g., "2024", "2025", "Fresher").
      * Extracts recruiter email addresses.
      * Identifies posts with direct application links.
  * **AI-Powered Email Generation:** Uses a local Ollama model (like Llama 3) to generate a personalized subject and body for each application based on the job post.
  * **Gmail Integration:** Automatically creates a draft in your Gmail, attaching your resume, ready for you to review and send.
  * **Google Sheets Logging:** Tracks every job post it finds, noting its status ("Drafted," "Pending - Link," "Pending - No Email") for easy follow-up.
  * **Privacy-First:** All personal data (name, email, resume) and AI generation run locally or are configured via a secure `.env` file.

## ⚙️ Workflow

The script operates with the following logic:

1.  **Monitor:** The Telethon client connects to Telegram and monitors the target `GROUP_NAME` for new messages.
2.  **Parse & Triage:** For each new message, the script decides:
      * **If it contains an "apply link" (`http`):** It logs the post to Google Sheets with the status `Pending - Link` for you to apply manually.
      * **If it's a "fresher post" AND has an email:**
        1.  It sends the job post text to your local Ollama LLM.
        2.  The LLM generates a custom `subject` and `body`.
        3.  The Gmail API creates a new draft with the generated content, your signature, and your resume attached.
        4.  It logs the action to Google Sheets with the status `Drafted`.
      * **If it's a "fresher post" but has NO email:** It logs the post to Google Sheets with the status `Pending - No Email` for manual review.
      * **If none of the above:** The message is ignored.

## 🛠️ Setup and Installation

Follow these steps to get the bot running.

### 1\. Prerequisites

  * **Python 3.9+**
  * **Ollama:** You must have [Ollama](https://ollama.com/) installed and running locally.
      * Pull a model: `ollama pull llama3` (or any model you prefer, like `mistral`).
      * Ensure Ollama is running in the background (`ollama serve`).
  * **A Telegram Account:** The account must be a member of the group you want to monitor.
  * **A Google Account:** (e.g., Gmail).

### 2\. Clone the Repository

```bash
git clone https://github.com/your-username/your-repo-name.git
cd your-repo-name
```

### 3\. Install Dependencies

Create a file named `requirements.txt` with the following content:

```txt
telethon
gspread
google-api-python-client
google-oauth2-credentials
python-dotenv
requests
```

Then, install the dependencies:

```bash
pip install -r requirements.txt
```

### 4\. Configure API Credentials

This is the most important step. You need to get credentials for Telegram and Google.

#### **Step 4.1: Telegram**

1.  Go to [my.telegram.org](https://my.telegram.org) and log in.
2.  Click on **"API development tools"**.
3.  Create a new application. You can use any name (e.g., "Job Bot").
4.  Copy the **`API_ID`** and **`API_HASH`**. You will add these to your `.env` file.

#### **Step 4.2: Google (Gmail & Sheets)**

You need to enable two separate APIs and get two different credential files.

**A. Google Sheets API (Service Account)**

This is for allowing the script to *write* to your Google Sheet without you logging in.

1.  Go to the [Google Cloud Console](https://console.cloud.google.com/).
2.  Create a new project (e.g., "Job-Bot").
3.  Go to **"APIs & Services" \> "Enabled APIs & services"**.
4.  Click **"+ ENABLE APIS AND SERVICES"** and enable the **"Google Sheets API"**.
5.  Go to **"Credentials"** \> **"+ CREATE CREDENTIALS"** \> **"Service account"**.
6.  Give it a name (e.g., "sheets-writer"), then click **"Create and Continue"** and **"Done"**.
7.  Find the service account you just created in the list and click on it.
8.  Go to the **"KEYS"** tab \> **"ADD KEY"** \> **"Create new key"**.
9.  Choose **"JSON"** and click **"Create"**. A JSON file will be downloaded.
10. **Rename this file** to `credentials.json` and place it in your project's root folder.
11. **Share your Google Sheet:**
      * Open the downloaded `credentials.json` file and copy the `client_email` (it looks like `...gserviceaccount.com`).
      * Open the Google Sheet you want to use and click the **"Share"** button.
      * Paste the `client_email` and give it **"Editor"** permissions.

**B. Gmail API (OAuth 2.0)**

This is for allowing the script to *draft emails on your behalf*.

1.  In the same Google Cloud project, go to **"APIs & Services"** and enable the **"Gmail API"**.
2.  Go to **"Credentials"** \> **"+ CREATE CREDENTIALS"** \> **"OAuth client ID"**.
3.  If prompted, configure the "OAuth consent screen". Choose **"External"** and fill in the required fields (App name, User support email, Developer contact). You can skip the rest for now.
4.  For "Application type", select **"Desktop app"**.
5.  Click **"Create"**. A new screen will show your "Client ID" and "Client secret".
6.  Click the **"DOWNLOAD JSON"** button.
7.  **Rename this file** to `client_secret.json` and place it in your project's root folder.
8.  **Generate `token.json` (One-time only):**
      * The first time you run the script, it will fail and ask you to authenticate.
      * A better way is to follow the [Google API Python Quickstart](https://developers.google.com/gmail/api/quickstart/python).
      * Download their `quickstart.py`, place it in your folder (with `client_secret.json`), and run it:
        ```bash
        python quickstart.py
        ```
      * This will open a browser window, ask you to log in and grant permissions.
      * After you approve, it will create a `token.json` file. This file stores your authentication.
      * You can now delete `quickstart.py`. Your main script will use `token.json` from now on.

### 5\. Set Up Environment Variables

1.  Create a copy of the example environment file:
    ```bash
    cp .env.example .env
    ```
2.  Open the `.env` file with a text editor and fill in all the required values.

### 6\. Add Your Resume

Place your resume PDF file in the root of the project directory. Make sure the filename matches what you set for `RESUME_PATH` in your `.env` file (e.g., `My_Resume.pdf`).

## ▶️ Usage

1.  **Start your local LLM:**

    ```bash
    ollama serve
    ```

    (This often runs in the background automatically).

2.  **Run the script:**

    ```bash
    python job_automation.py
    ```

The script will launch, connect to Telegram, and start checking for new messages. You will see console output when it finds jobs, generates emails, or logs to Sheets.

> **Note:** The first time you run it, Telethon will ask you to log in to your Telegram account by entering your phone number and a code sent to you. It will create a `.session` file to stay logged in.

## 🔧 Configuration

All configuration is handled in the `.env` file. Here are the most important variables to customize:

| Variable | Description |
| :--- | :--- |
| `GROUP_NAME` | The **exact** name of the Telegram group you want to monitor. |
| `REVIEW_MODE` | **`True`** (default): Creates drafts in Gmail. **`False`**: Sends emails *immediately*. |
| `OLLAMA_MODEL` | The name of the Ollama model to use (e.g., `llama3`, `mistral`). |
| `USER_FULL_NAME` | Your full name, used in email subjects and signatures. |
| `USER_PROMPT_PERSONA` | This is **critical** for the LLM. Describe yourself professionally (e.g., "a skilled 2025 B.E. Computer Science graduate..."). |
| `GSHEETS_ID_COL_INDEX` | The column number (1-indexed) in your sheet to store message IDs for duplicate checking (e.g., `9` for Column I). |
| `USER_...` (Email, Phone) | The rest of your personal details used to build the email signature. |

## ⚠️ Disclaimer

This tool is for personal use to assist in the job application process. Always review drafted emails for accuracy and professionalism before sending. The author is not responsible for any emails sent or opportunities missed.

## License

This project is licensed under the MIT License. See the `LICENSE` file for details.