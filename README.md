# 진단서 PDF 텍스트 추출 및 진단코드(KCD) 적재 가이드

설계사가 업로드한 진단서 PDF에서 텍스트를 추출하고(암호화 PDF 비밀번호 입력 지원), 상병마스터 데이터를 Firebase Firestore에 1만 건 단위로 안전하게 적재하기 위한 Django 프로젝트 설정 문서입니다.

---

## 1단계: 폴더 준비 및 가상환경·패키지 설치

Windows 터미널(PowerShell 또는 CMD)을 열고 아래 명령어를 순서대로 입력합니다.

### 1) 루트 폴더 생성 및 이동
```powershell
mkdir D:\hong\project\webpython -Force
cd D:\hong\project\webpython
```

### 2) 가상환경 생성 및 활성화
```powershell
python -m venv venv
.\venv\Scripts\activate
```

### 3) 필수 패키지 설치
암호화된 PDF 처리를 위해 `cryptography`를 함께 설치합니다.
```powershell
pip install django pypdf cryptography
```

---

## 2단계: Django 프로젝트 및 앱 생성

터미널 경로가 `(venv) D:\hong\project\webpython>` 인 상태에서 아래 명령어를 실행합니다.

### 1) 현재 폴더를 루트로 Django 프로젝트 생성
마지막 점(`.`)을 반드시 포함해 실행합니다.
```powershell
django-admin startproject config .
```

### 2) `diagnosis` 앱 생성
```powershell
python manage.py startapp diagnosis
```

---

## 3단계: 초기 폴더 구조 확인

아래 구조가 되도록 필요한 폴더(`services`, `templates`)와 파일을 생성합니다.

```text
D:\hong\project\webpython\
├── venv\
├── manage.py
├── config\
│   ├── settings.py
│   └── urls.py
└── diagnosis\
    ├── services\
    │   ├── __init__.py
    │   └── pdf_extractor.py
    ├── templates\
    │   └── upload.html
    ├── urls.py
    └── views.py
```

---

## 4단계: 각 파일 코드 작성

### 4-1. `D:\hong\project\webpython\config\settings.py`
`INSTALLED_APPS` 리스트 맨 아래에 `"diagnosis"`를 추가합니다.

```python
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "diagnosis",
]
```

### 4-2. `D:\hong\project\webpython\config\urls.py`
기존 내용을 지우고 아래 코드로 덮어씁니다.

```python
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("diagnosis.urls")),
]
```

### 4-3. `D:\hong\project\webpython\diagnosis\urls.py` (새로 생성)
`diagnosis` 폴더 안에 `urls.py`를 새로 만들고 아래 코드를 넣습니다.

```python
from django.urls import path
from . import views

urlpatterns = [
    path("upload/", views.upload_diagnosis_pdf, name="upload_diagnosis_pdf"),
]
```

### 4-4. `D:\hong\project\webpython\diagnosis\services\pdf_extractor.py` (새로 생성)
`diagnosis` 안에 `services` 폴더를 만들고, 빈 `__init__.py`와 함께 `pdf_extractor.py`를 생성해 아래 코드를 넣습니다.

```python
import io
from django.core.files.uploadedfile import UploadedFile
from pypdf import PdfReader


class PdfPasswordRequiredError(Exception):
  """암호화된 PDF인데 비밀번호가 전달되지 않았을 때 발생"""


class PdfInvalidPasswordError(Exception):
  """전달된 비밀번호로 PDF 암호 해제에 실패했을 때 발생"""


def extract_text_from_uploaded_pdf(
    uploaded_file: UploadedFile,
    password: str | None = None,
) -> str:
  file_bytes = uploaded_file.read()
  reader = PdfReader(io.BytesIO(file_bytes))

  if reader.is_encrypted:
    if not password:
      raise PdfPasswordRequiredError("PDF에 비밀번호가 설정되어 있습니다.")

    decrypt_result = reader.decrypt(password)
    if not decrypt_result:
      raise PdfInvalidPasswordError("PDF 비밀번호가 올바르지 않습니다.")

  pages_text = []
  for idx, page in enumerate(reader.pages, start=1):
    extracted = page.extract_text() or ""
    cleaned = extracted.strip()
    if cleaned:
      pages_text.append(f"[페이지 {idx}]\n{cleaned}")

  full_text = "\n\n".join(pages_text).strip()
  if not full_text:
    raise ValueError(
        "추출된 텍스트가 없습니다. 스캔/이미지 PDF이거나 텍스트 레이어가 없는"
        " 파일일 수 있습니다."
    )

  return full_text
```

### 4-5. `D:\hong\project\webpython\diagnosis\views.py`
기존 내용을 지우고 아래 코드로 덮어씁니다.

```python
from django import forms
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_http_methods
from .services.pdf_extractor import (
    PdfInvalidPasswordError,
    PdfPasswordRequiredError,
    extract_text_from_uploaded_pdf,
)


class PdfUploadForm(forms.Form):
  pdf_file = forms.FileField(label="진단서 PDF")
  pdf_password = forms.CharField(
      label="PDF 비밀번호",
      required=False,
      widget=forms.PasswordInput(attrs={"placeholder": "암호화된 PDF인 경우 입력"}),
  )


@require_http_methods(["GET", "POST"])
def upload_diagnosis_pdf(request):
  if request.method == "POST":
    form = PdfUploadForm(request.POST, request.FILES)
    if not form.is_valid():
      return JsonResponse(
          {"error": "유효한 입력값을 확인해 주세요."}, status=400
      )

    uploaded_file = form.cleaned_data["pdf_file"]
    password = form.cleaned_data.get("pdf_password") or None

    if not uploaded_file.name.lower().endswith(".pdf"):
      return JsonResponse(
          {"error": "PDF 형식(.pdf)만 업로드할 수 있습니다."}, status=400
      )

    try:
      extracted_text = extract_text_from_uploaded_pdf(
          uploaded_file, password=password
      )
      return JsonResponse(
          {
              "filename": uploaded_file.name,
              "extracted_text": extracted_text,
          }
      )
    except PdfPasswordRequiredError as e:
      return JsonResponse(
          {
              "status": "password_required",
              "message": str(e),
          },
          status=200,
      )
    except PdfInvalidPasswordError as e:
      return JsonResponse(
          {
              "status": "invalid_password",
              "error": str(e),
          },
          status=400,
      )
    except ValueError as e:
      return JsonResponse({"error": str(e)}, status=400)
    except Exception:
      return JsonResponse(
          {"error": "PDF 텍스트 추출 중 오류가 발생했습니다."}, status=500
      )

  form = PdfUploadForm()
  return render(request, "upload.html", {"form": form})
```

### 4-6. `D:\hong\project\webpython\diagnosis\templates\upload.html` (새로 생성)
`diagnosis` 안에 `templates` 폴더를 만들고 `upload.html`을 생성해 아래 코드를 넣습니다.

```html
<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <title>진단서 PDF 텍스트 추출</title>
</head>
<body>
  <h2>진단서 PDF 업로드</h2>
  <form id="pdf-form" method="post" enctype="multipart/form-data">
    {% csrf_token %}
    <div>
      <label for="id_pdf_file">진단서 PDF:</label>
      <input type="file" id="id_pdf_file" name="pdf_file" accept=".pdf" required />
    </div>

    <div id="password-box" style="display: none; margin-top: 10px;">
      <label for="id_pdf_password">PDF 비밀번호:</label>
      <input type="password" id="id_pdf_password" name="pdf_password" />
    </div>

    <button type="submit" style="margin-top: 12px;">텍스트 추출</button>
  </form>

  <p id="message" style="color: #b45309;"></p>
  <pre id="result"></pre>

  <script>
    const form = document.getElementById("pdf-form");
    const passwordBox = document.getElementById("password-box");
    const passwordInput = document.getElementById("id_pdf_password");
    const messageEl = document.getElementById("message");
    const resultEl = document.getElementById("result");

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      messageEl.textContent = "";
      resultEl.textContent = "";

      const formData = new FormData(form);
      const res = await fetch(form.action || window.location.pathname, {
        method: "POST",
        body: formData,
      });
      const data = await res.json();

      if (data.status === "password_required") {
        passwordBox.style.display = "block";
        passwordInput.focus();
        messageEl.textContent = data.message || "비밀번호를 입력한 뒤 다시 시도해 주세요.";
        return;
      }

      if (!res.ok || data.error) {
        messageEl.textContent = data.error || "처리 중 오류가 발생했습니다.";
        return;
      }

      resultEl.textContent = data.extracted_text;
    });
  </script>
</body>
</html>
```

---

## 5단계: 서버 실행

터미널에서 아래 명령어를 순서대로 실행합니다.

```powershell
# 1) 기본 DB 마이그레이션 (최초 1회)
python manage.py migrate

# 2) 개발 서버 실행
python manage.py runserver
```

---

## 6단계: 접속 및 테스트

브라우저에서 아래 주소로 접속해 진단서 PDF를 업로드합니다.

* `http://127.0.0.1:8000/upload/`

---

## 7단계: 상병마스터 데이터 확보

* 공공데이터포털: `https://www.data.go.kr/data/15067467/fileData.do`
* 다운로드한 파일(예: `diagnosis_data_20260331.csv`)을 프로젝트 루트(`D:\hong\project\webpython\`)에 두고 진행합니다.

---

## 8단계: Firebase 연동 및 1만 건 단위 데이터 적재

### 1) Firebase 콘솔 및 키 파일 준비
* Firebase 콘솔에서 Firestore Database를 생성합니다.
  * 콘솔 링크 예시: `https://console.firebase.google.com/project/webpython-b432a/firestore/databases/-default-/data`
* **프로젝트 설정 > 서비스 계정 > 새 비공개 키 생성**으로 JSON 키를 내려받아 `D:\hong\project\webpython\secrets\firebase-key.json`에 저장합니다.

### 2) 패키지 설치
```powershell
pip install firebase-admin
```

### 3) Firebase 클라이언트 및 적재 커맨드 파일 생성
커스텀 커맨드 인식을 위해 `management` 및 `commands` 폴더에 각각 빈 `__init__.py`를 생성합니다.

#### `D:\hong\project\webpython\diagnosis\services\firebase_client.py`
```python
import os
import firebase_admin
from firebase_admin import credentials, firestore


def get_firestore_client():
  if not firebase_admin._apps:
    cred_path = os.environ.get(
        "FIREBASE_CREDENTIALS_PATH",
        r"D:\hong\project\webpython\secrets\firebase-key.json",
    )
    cred = credentials.Certificate(cred_path)
    firebase_admin.initialize_app(cred)
  return firestore.client()
```

#### `D:\hong\project\webpython\diagnosis\management\commands\import_diagnosis_codes.py`
```python
import csv
import re
import time
from django.core.management.base import BaseCommand
from diagnosis.services.firebase_client import get_firestore_client


def clean_str(val) -> str:
  return (val or "").strip()


def get_last_imported_row_number(collection) -> int:
  from google.cloud import firestore as gc_firestore

  docs = (
      collection.order_by(
          "__name__", direction=gc_firestore.Query.DESCENDING
      )
      .limit(50)
      .stream()
  )

  max_num = 0
  pattern = re.compile(r"^row_(\d+)$")
  for doc in docs:
    match = pattern.match(doc.id)
    if match:
      num = int(match.group(1))
      if num > max_num:
        max_num = num
  return max_num


class Command(BaseCommand):
  help = (
      "상병마스터 CSV 파일을 Firestore diagnosis_codes 컬렉션에 1만 건 단위로"
      " 안전 적재합니다."
  )

  def add_arguments(self, parser):
    parser.add_argument("csv_path", type=str, help="CSV 파일 경로")
    parser.add_argument(
        "--encoding",
        type=str,
        default="cp949",
        help="파일 인코딩 (기본값: cp949, 필요 시 utf-8-sig)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=10000,
        help="이번 실행에서 적재할 최대 건수 (기본값: 10000, 0이면 끝까지)",
    )
    parser.add_argument(
        "--skip",
        type=int,
        default=None,
        help="앞에서 건너뛸 유효 데이터 행 수",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help=(
            "Firestore의 마지막 row_XXXXXX 번호를 찾아 그다음부터 자동으로"
            " 이어받기"
        ),
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=100,
        help="한 번에 커밋할 문서 수 (기본값: 100)",
    )
    parser.add_argument(
        "--sleep",
        type=float,
        default=1.5,
        help="배치 커밋 후 대기 시간(초) (기본값: 1.5)",
    )

  def handle(self, *args, **options):
    csv_path = options["csv_path"]
    encoding = options["encoding"]
    limit = options["limit"]
    resume = options["resume"]
    batch_size = max(1, min(options["batch_size"], 500))
    sleep_sec = max(0.0, options["sleep"])

    db = get_firestore_client()
    collection = db.collection("diagnosis_codes")

    if options["skip"] is not None:
      skip = max(0, options["skip"])
    elif resume:
      last_num = get_last_imported_row_number(collection)
      skip = last_num
      self.stdout.write(
          f"[자동 이어받기] Firestore 마지막 행 번호: {last_num}건 →"
          f" {skip}건까지 들어간 상태이며 {skip + 1}번째 행부터 이어 넣습니다."
      )
    else:
      skip = 0

    batch = db.batch()
    batch_count = 0
    seen_valid_count = 0
    inserted_count = 0
    last_written_row = skip
    reached_end_of_file = True

    with open(csv_path, mode="r", encoding=encoding, newline="") as f:
      reader = csv.DictReader(f)
      if reader.fieldnames:
        reader.fieldnames = [name.strip() for name in reader.fieldnames]

      for row in reader:
        code = clean_str(row.get("상병기호"))
        name_ko = clean_str(row.get("한글명"))
        name_en = clean_str(row.get("영문명"))

        if not code and not name_ko:
          continue

        seen_valid_count += 1
        if seen_valid_count <= skip:
          continue

        doc_id = f"row_{seen_valid_count:06d}"
        doc_ref = collection.document(doc_id)

        batch.set(
            doc_ref,
            {
                "code": code,
                "name_ko": name_ko,
                "name_en": name_en,
                "complete_code_yn": clean_str(row.get("완전코드구분")),
                "main_sick_yn": clean_str(row.get("주상병사용구분")),
                "infectious_type": clean_str(row.get("법정감염병구분")),
                "gender_type": clean_str(row.get("성별구분")),
                "max_age": clean_str(row.get("상한연령")),
                "min_age": clean_str(row.get("하한연령")),
                "medical_system_type": clean_str(row.get("양한방구분")),
            },
        )
        batch_count += 1
        inserted_count += 1
        last_written_row = seen_valid_count

        if batch_count >= batch_size:
          batch.commit()
          batch = db.batch()
          batch_count = 0
          self.stdout.write(
              f"진행 중... 이번 실행 {inserted_count}건 추가 | 현재 누적"
              f" {last_written_row}번째 행까지 적재됨"
          )
          if sleep_sec > 0:
            time.sleep(sleep_sec)

        if limit > 0 and inserted_count >= limit:
          reached_end_of_file = False
          break

    if batch_count > 0:
      batch.commit()
      self.stdout.write(
          f"남은 {batch_count}건 커밋 완료 | 현재 누적 {last_written_row}번째"
          " 행까지 적재됨"
      )

    if reached_end_of_file and limit > 0 and inserted_count < limit:
      self.stdout.write(
          self.style.SUCCESS(
              "CSV 끝까지 모두 적재 완료! "
              f"이번 실행: {inserted_count}건 | 최종 누적:"
              f" {last_written_row}번째 행"
          )
      )
    else:
      self.stdout.write(
          self.style.SUCCESS(
              "1차 구간 적재 완료! "
              f"이번 실행: {inserted_count}건 | 현재까지 총"
              f" {last_written_row}번째 행까지 적재됨"
          )
      )
      self.stdout.write(
          "다음 1만 건을 이어 넣으려면 --resume 옵션을 붙여 다시 실행하세요."
      )
```

### 4) 데이터 적재 실행

#### 4-1. 첫 번째 1만 건 넣기 (`--limit` 기본값이 `10000`이므로 생략 가능)
```powershell
python manage.py import_diagnosis_codes "diagnosis_data_20260331.csv" --encoding cp949
```

#### 4-2. 그다음 1만 건 이어 넣기 (`--resume`)
```powershell
python manage.py import_diagnosis_codes "diagnosis_data_20260331.csv" --encoding cp949 --resume
```

---

## 9단계: 최종 패키지 및 폴더 구조

```text
D:\hong\project\webpython\
├── venv\
├── secrets\
│   └── firebase-key.json
├── config\
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── diagnosis\
│   ├── __init__.py
│   ├── admin.py
│   ├── apps.py
│   ├── models.py
│   ├── tests.py
│   ├── urls.py
│   ├── views.py
│   ├── management\
│   │   ├── __init__.py
│   │   └── commands\
│   │       ├── __init__.py
│   │       └── import_diagnosis_codes.py
│   ├── services\
│   │   ├── __init__.py
│   │   ├── firebase_client.py
│   │   ├── pdf_encryptor.py
│   │   └── pdf_extractor.py
│   └── templates\
│       ├── encrypt.html
│       └── upload.html
├── diagnosis_data_20260331.csv
├── manage.py
└── README.md
```
