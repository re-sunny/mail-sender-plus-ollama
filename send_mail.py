import json
import mimetypes
import os
import re
import smtplib
import urllib.error
import urllib.request
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from dotenv import load_dotenv


def load_env_file() -> None:
    env_path = Path(__file__).resolve().with_name(".env")
    load_dotenv(dotenv_path=env_path, override=False, encoding="utf-8-sig")


def get_env(name: str, default: str = "") -> str:
    return (os.getenv(name, default) or "").strip()


def add_attachment(message: EmailMessage, file_path: str) -> None:
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"Attachment not found: {file_path}")

    ctype, encoding = mimetypes.guess_type(path.name)
    if ctype is None or encoding is not None:
        ctype = "application/octet-stream"
    maintype, subtype = ctype.split("/", 1)

    with path.open("rb") as f:
        message.add_attachment(
            f.read(),
            maintype=maintype,
            subtype=subtype,
            filename=path.name,
        )


def parse_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "y"}


def replace_date_tokens(text: str, today: str) -> str:
    return text.replace("(날짜)", today).replace("{date}", today)

def format_korean_date(dt: datetime) -> str:
    return f"{dt:%y}년 {dt.month}월 {dt.day}일"


def is_valid_quote_line(text: str) -> bool:
    candidate = text.strip()
    if "\n" in candidate or not candidate:
        return False
    if re.search(r"[\u4e00-\u9fff]", candidate):
        return False
    if re.search(r"[A-Za-z]", candidate):
        return False
    # Allow both:
    # 1) "문장" — 저자명
    # 2) 문장 — 저자명
    return bool(
        re.fullmatch(r'"[^"\n]+" — [^\n"]+', candidate)
        or re.fullmatch(r'[^"\n].* — [^\n"]+', candidate)
    )


def generate_quote_text(base_url: str, model: str, prompt: str, timeout_seconds: int) -> str:
    api_url = f"{base_url.rstrip('/')}/api/generate"
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
    }
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        api_url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            body = response.read().decode("utf-8")
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Ollama request failed: {exc}") from exc

    parsed = json.loads(body)
    result = parsed.get("response", "").strip()
    if not result:
        raise RuntimeError("Ollama returned empty response.")
    return result


def generate_quote_text_with_retry(
    base_url: str,
    model: str,
    prompt: str,
    timeout_seconds: int,
    max_retries: int,
) -> str:
    retry_hint = '\n\n다시 강조: 반드시 한 줄만 출력. 형식은 정확히 "문장" — 저자명'
    current_prompt = prompt

    for attempt in range(1, max_retries + 1):
        response = generate_quote_text(base_url, model, current_prompt, timeout_seconds)
        print(f"[OLLAMA][attempt {attempt}/{max_retries}] raw response:")
        print(response)
        if is_valid_quote_line(response):
            return response.strip()

        print(f"Invalid quote format from Ollama (attempt {attempt}/{max_retries}). Retrying...")
        current_prompt = prompt + retry_hint

    raise RuntimeError("Ollama returned invalid quote format repeatedly.")


def create_default_report_attachment(today: str, quote_text: str) -> Path:
    output_dir = Path("generated_reports")
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / f"report_{today}.txt"
    report_path.write_text(f"{quote_text}\n", encoding="utf-8")
    return report_path


def fallback_quote() -> str:
    return "\"성공은 열정을 잃지 않고 실패를 거듭할 수 있는 능력이다.\" — 윈스턴 처칠"


def main() -> None:
    load_env_file()

    smtp_host = get_env("SMTP_HOST", "smtp.gmail.com")
    smtp_port_raw = get_env("SMTP_PORT", "465")
    smtp_user = get_env("SMTP_USER")
    smtp_password = get_env("SMTP_PASSWORD")
    smtp_use_ssl = parse_bool(get_env("SMTP_USE_SSL", "true"))

    mail_from = get_env("MAIL_FROM", smtp_user)
    mail_to = get_env("MAIL_TO")
    mail_subject = get_env("MAIL_SUBJECT", "(날짜) 오늘의 명언")
    mail_body = get_env("MAIL_BODY", "오늘의 명언을 전달드립니다.")
    attachment_path = get_env("MAIL_ATTACHMENT_PATH")

    ollama_base_url = get_env("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    ollama_model = get_env("OLLAMA_MODEL", "qwen2.5:7b")
    ollama_timeout_raw = get_env("OLLAMA_TIMEOUT_SECONDS", "60")
    ollama_max_retries_raw = get_env("OLLAMA_MAX_RETRIES", "3")
    ollama_prompt = get_env(
        "OLLAMA_PROMPT",
        (
            "한국어 명언 1개만 정확히 한 줄로 출력해. "
            "형식: \"문장\" — 저자명 "
            "설명, 번호, 추가 문장은 절대 쓰지 마."
        ),
    )

    missing = []
    if not smtp_user:
        missing.append("SMTP_USER")
    if not smtp_password:
        missing.append("SMTP_PASSWORD")
    if not mail_to:
        missing.append("MAIL_TO")

    if missing:
        print(f"Missing required settings in .env: {', '.join(missing)}")
        return

    try:
        smtp_port = int(smtp_port_raw)
    except ValueError:
        print(f"Invalid SMTP_PORT: {smtp_port_raw}")
        return

    try:
        ollama_timeout = int(ollama_timeout_raw)
    except ValueError:
        print(f"Invalid OLLAMA_TIMEOUT_SECONDS: {ollama_timeout_raw}")
        return

    try:
        ollama_max_retries = int(ollama_max_retries_raw)
    except ValueError:
        print(f"Invalid OLLAMA_MAX_RETRIES: {ollama_max_retries_raw}")
        return

    if ollama_max_retries < 1:
        print("OLLAMA_MAX_RETRIES must be >= 1")
        return

    now = datetime.now()
    today = format_korean_date(now)
    mail_subject = replace_date_tokens(mail_subject, today)
    mail_body = replace_date_tokens(mail_body, today)
    mail_body = mail_body.replace("\\n", "\n")

    try:
        quote_text = generate_quote_text_with_retry(
            base_url=ollama_base_url,
            model=ollama_model,
            prompt=ollama_prompt,
            timeout_seconds=ollama_timeout,
            max_retries=ollama_max_retries,
        )
    except Exception as exc:
        print("[WARN] Ollama 명언 생성 실패 -> 기본 명언으로 대체합니다.")
        print(f"[WARN] 상세 사유: {exc}")
        quote_text = fallback_quote()

    if not attachment_path:
        attachment_path = str(create_default_report_attachment(today, quote_text))

    msg = EmailMessage()
    msg["From"] = mail_from
    msg["To"] = mail_to
    msg["Subject"] = mail_subject
    msg.set_content(mail_body)
    add_attachment(msg, attachment_path)

    if smtp_use_ssl:
        with smtplib.SMTP_SSL(smtp_host, smtp_port) as server:
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
    else:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)

    print(f"Email sent successfully. Attachment: {attachment_path}")


if __name__ == "__main__":
    main()
