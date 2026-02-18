# Python + Ollama로 "오늘의 명언 메일 자동 발송 RPA" 만들기

## 1. 목표

매일 한 번, 아래 작업을 자동으로 수행하는 RPA를 만들었다.

1. Ollama(`qwen2.5:7b`)로 오늘의 명언 1줄 생성
2. 메일 본문은 고정 문구로 발송
3. 첨부 `.txt` 파일에는 명언 1줄만 저장

최종 메일 형태:

- 제목: `26년 2월 18일 오늘의 명언` (날짜 자동 치환)
- 본문: `오늘의 명언을 전달드립니다.`
- 첨부: `generated_reports/report_26년 2월 18일.txt` (명언 1줄)

---

## 2. 프로젝트 구조

```text
codex_rpa_prac/
├─ send_mail.py
├─ .env
├─ .env.example
├─ requirements.txt
├─ README.md
└─ generated_reports/
```

---

## 3. 사용 기술

- Python 3.11+
- `python-dotenv`
- SMTP (Gmail)
- Ollama Local API (`/api/generate`)
- 모델: `qwen2.5:7b`

---

## 4. 핵심 구현 포인트

### 4-1. `.env` 안정 로딩

실행 위치가 달라도 환경변수를 읽도록, 스크립트 경로 기준으로 `.env`를 로딩했다.

```python
env_path = Path(__file__).resolve().with_name(".env")
load_dotenv(dotenv_path=env_path, override=False, encoding="utf-8-sig")
```

### 4-2. 날짜 포맷 치환

`(날짜)` / `{date}` 토큰을 `26년 2월 18일` 형식으로 치환했다.

```python
def format_korean_date(dt: datetime) -> str:
    return f"{dt:%y}년 {dt.month}월 {dt.day}일"
```

### 4-3. Ollama 응답 형식 검증 + 재시도

모델 응답이 깨질 수 있어서 다음 조건을 통과해야만 사용한다.

- 한 줄이어야 함
- `문장 — 저자명` 형식
- 한문(한자) 금지
- 영어 금지

실패 시 `OLLAMA_MAX_RETRIES` 횟수만큼 자동 재요청하고, 그래도 실패하면 기본 명언으로 폴백한다.

### 4-4. 첨부파일 내용 최소화

첨부 `.txt`에는 명언 한 줄만 넣도록 처리했다.

```python
report_path.write_text(f"{quote_text}\n", encoding="utf-8")
```

---

## 5. 실행 방법

### 5-1. 의존성 설치

```powershell
pip install -r .\requirements.txt
```

### 5-2. Ollama 준비

```powershell
ollama serve
ollama pull qwen2.5:7b
```

이미 모델이 설치되어 있으면 `pull`은 생략 가능.

### 5-3. `.env` 설정 예시

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=465
SMTP_USER=your_account@gmail.com
SMTP_PASSWORD=your_app_password
SMTP_USE_SSL=true

MAIL_FROM=your_account@gmail.com
MAIL_TO=receiver@example.com
MAIL_SUBJECT=(날짜) 오늘의 명언
MAIL_BODY=오늘의 명언을 전달드립니다.
MAIL_ATTACHMENT_PATH=

OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen2.5:7b
OLLAMA_TIMEOUT_SECONDS=60
OLLAMA_MAX_RETRIES=5
OLLAMA_PROMPT=한국어 명언 1개만 정확히 한 줄로 출력해. 한글과 기본 문장부호만 사용하고 영어/한문(한자)은 절대 쓰지 마. 형식: "문장" — 저자명 설명, 번호, 추가 문장은 절대 쓰지 마.
```

### 5-4. 실행

```powershell
python .\send_mail.py
```

---

## 6. 트러블슈팅 정리

### 6-1. `Missing required environment variable`

- 원인: `.env` 미로딩 (작업 디렉터리 문제)
- 해결: `Path(__file__)` 기준 `.env` 고정 로딩

### 6-2. `SMTPAuthenticationError: 5.7.9 Application-specific password required`

- 원인: Gmail 일반 비밀번호 사용
- 해결: 2단계 인증 + 앱 비밀번호 사용

### 6-3. `ollama serve` 포트 충돌

- 메시지: `127.0.0.1:11434 ... Only one usage ...`
- 의미: 이미 Ollama 서버 실행 중
- 해결: 새 터미널에서 바로 `python .\send_mail.py` 실행

### 6-4. 모델 응답 깨짐(영문/한문/불필요 문장)

- 해결: 응답 검증 + 재시도 + 폴백 명언 도입

---

## 7. 보안 체크리스트

1. `.env`는 절대 원격 저장소에 업로드하지 않는다.
2. 저장소에는 `.env.example`만 올린다.
3. 앱 비밀번호 노출 시 즉시 폐기 후 재발급한다.

---

## 8. 마무리

이번 자동화는 단순 메일 발송을 넘어서, 로컬 LLM 응답 품질 이슈를 운영 관점에서 다뤘다는 점이 핵심이다.

- 실패 가능한 AI 출력을 검증하고
- 재시도하고
- 끝까지 실패하면 폴백으로 서비스 연속성을 유지한다.

다음 단계로는 Windows 작업 스케줄러에 등록해 완전 무인 운영으로 확장할 수 있다.
