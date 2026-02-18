# Mail Sending RPA (Python + Ollama)

오늘의 명언을 AI(Ollama)로 생성해서 자동 메일 발송하는 템플릿입니다.

## 1) Install dependencies

```powershell
pip install -r .\requirements.txt
```

## 2) Prepare Ollama

```powershell
ollama serve
ollama pull qwen2.5:7b
```

기본 API 주소는 `http://127.0.0.1:11434`입니다.

## 3) Configure `.env`

`.env.example`를 참고해서 설정하세요.

핵심 값:
- `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_TO`
- `OLLAMA_MODEL` (예: `qwen2.5:7b`)
- `OLLAMA_MAX_RETRIES` (형식이 깨질 때 재질문 횟수)

`MAIL_BODY`는 `오늘의 명언을 전달드립니다.`처럼 고정 문구만 사용합니다.

## 4) Run

```powershell
python .\send_mail.py
```

동작:
- `(날짜)` 또는 `{date}` -> 실행일(`YYYY-MM-DD`) 자동 치환
- Ollama로 명언 1줄 생성 (`"문장" — 저자명`)
- 응답 형식이 깨지거나 중국어 문자가 섞이면 자동 재질문 (`OLLAMA_MAX_RETRIES`)
- `MAIL_ATTACHMENT_PATH`가 비어 있으면 `generated_reports/report_YYYY-MM-DD.txt` 자동 생성 후 첨부
- 자동 생성된 txt에는 명언 한 줄만 들어갑니다.

## 5) Gmail note

- 일반 비밀번호 대신 앱 비밀번호(App Password) 사용
- 2단계 인증 활성화 후 앱 비밀번호 발급
