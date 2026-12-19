# 진단서 PDF 텍스트 추출, 암호화 및 CSV 기반 진단코드(KCD) 조회 가이드

설계사가 업로드한 진단서 PDF에서 텍스트를 추출하고(암호화 PDF 비밀번호 입력 지원), PDF 암호화 다운로드 및 로컬 CSV(`diagnosis_data_20260331.csv`) 기반 상병코드(KCD) 조회를 수행하기 위한 Django 프로젝트 설정 문서입니다.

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

### 4-3. `D:\hong\project\webpython\diagnosis\urls.py`
앱 내 URL을 연결합니다.

```python
from django.urls import path
from . import views

urlpatterns = [
    path("upload/", views.upload_diagnosis_pdf, name="upload_diagnosis_pdf"),
    path("encrypt/", views.encrypt_diagnosis_pdf, name="encrypt_diagnosis_pdf"),
    path("codes/", views.codes_lookup, name="codes_lookup"),
]
```

### 4-4. `D:\hong\project\webpython\diagnosis\services\pdf_extractor.py`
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

### 4-5. `D:\hong\project\webpython\diagnosis\services\pdf_encryptor.py`
업로드된 PDF에 비밀번호(`AES-256`)를 설정해 바이트로 반환합니다.

```python
import io
from django.core.files.uploadedfile import UploadedFile
from pypdf import PdfReader, PdfWriter


def encrypt_uploaded_pdf(
    uploaded_file: UploadedFile,
    user_password: str,
    owner_password: str | None = None,
) -> bytes:
  if not user_password:
    raise ValueError("설정할 비밀번호를 입력해 주세요.")

  file_bytes = uploaded_file.read()
  reader = PdfReader(io.BytesIO(file_bytes))

  if reader.is_encrypted:
    raise ValueError("이미 암호화된 PDF 파일입니다.")

  writer = PdfWriter()
  for page in reader.pages:
    writer.add_page(page)

  if reader.metadata:
    writer.add_metadata(reader.metadata)

  writer.encrypt(
      user_password=user_password,
      owner_password=owner_password or user_password,
      algorithm="AES-256",
  )

  out_stream = io.BytesIO()
  writer.write(out_stream)
  return out_stream.getvalue()
```

### 4-6. `D:\hong\project\webpython\diagnosis\services\csv_code_matcher.py`
로컬 CSV 파일을 읽어 메모리에 캐싱하고(파일 수정 시각 `mtime` 변경 시 자동 갱신), 상병기호 순 정렬 및 검색 결과를 반환합니다.

```python
import csv
from difflib import SequenceMatcher
import os
import re
from django.conf import settings

_CSV_CACHE_DATA: list[dict] = []
_CSV_CACHE_PATH: str | None = None
_CSV_CACHE_MTIME: float | None = None
_CSV_CACHE_ENCODING: str | None = None


def clean_str(val) -> str:
  return (val or "").strip()


def normalize_text(text: str) -> str:
  text = (text or "").lower()
  text = re.sub(r"[^0-9a-z가-힣\s]", " ", text)
  return re.sub(r"\s+", " ", text).strip()


def get_diagnosis_csv_path() -> str:
  return str(
      getattr(
          settings,
          "DIAGNOSIS_CSV_PATH",
          os.path.join(settings.BASE_DIR, "diagnosis_data_20260331.csv"),
      )
  )


def load_diagnosis_codes_from_csv(
    csv_path: str | None = None,
    encoding: str | None = None,
    force_reload: bool = False,
) -> list[dict]:
  global _CSV_CACHE_DATA, _CSV_CACHE_PATH, _CSV_CACHE_MTIME, _CSV_CACHE_ENCODING

  target_path = csv_path or get_diagnosis_csv_path()
  target_encoding = encoding or getattr(settings, "DIAGNOSIS_CSV_ENCODING", "cp949")

  if not os.path.exists(target_path):
    raise FileNotFoundError(f"진단코드 CSV 파일을 찾을 수 없습니다: {target_path}")

  current_mtime = os.path.getmtime(target_path)

  if (
      not force_reload
      and _CSV_CACHE_DATA
      and _CSV_CACHE_PATH == target_path
      and _CSV_CACHE_MTIME == current_mtime
      and _CSV_CACHE_ENCODING == target_encoding
  ):
    return _CSV_CACHE_DATA

  items: list[dict] = []
  with open(target_path, mode="r", encoding=target_encoding, newline="") as f:
    reader = csv.DictReader(f)
    if reader.fieldnames:
      reader.fieldnames = [name.strip() for name in reader.fieldnames]

    for row in reader:
      code = clean_str(row.get("상병기호"))
      name_ko = clean_str(row.get("한글명"))
      name_en = clean_str(row.get("영문명"))

      if not code and not name_ko:
        continue

      norm_ko = normalize_text(name_ko)
      norm_en = normalize_text(name_en)

      items.append({
          "code": code,
          "code_upper": code.upper(),
          "name_ko": name_ko,
          "name_en": name_en,
          "norm_ko": norm_ko,
          "norm_en": norm_en,
          "compact_ko": norm_ko.replace(" ", ""),
          "compact_en": norm_en.replace(" ", ""),
      })

  _CSV_CACHE_DATA = items
  _CSV_CACHE_PATH = target_path
  _CSV_CACHE_MTIME = current_mtime
  _CSV_CACHE_ENCODING = target_encoding
  return _CSV_CACHE_DATA


def search_diagnosis_codes(
    query_text: str,
    limit: int | None = None,
) -> list[dict]:
  codes = load_diagnosis_codes_from_csv()
  raw_q = clean_str(query_text)
  if not raw_q:
    return []

  q_upper = raw_q.upper().replace(" ", "")
  norm_q = normalize_text(raw_q)
  compact_q = norm_q.replace(" ", "")
  tokens = [t for t in norm_q.split() if len(t) >= 2]

  results = []
  for item in codes:
    match_weight = 0.0

    if q_upper == item["code_upper"]:
      match_weight += 1.5
    elif item["code_upper"].startswith(q_upper) and len(q_upper) >= 2:
      match_weight += 1.0

    if compact_q and compact_q == item["compact_ko"]:
      match_weight += 1.2
    elif compact_q and (
        compact_q in item["compact_ko"]
        or compact_q in item["compact_en"]
        or (item["compact_ko"] and item["compact_ko"] in compact_q)
    ):
      match_weight += 0.75

    if tokens:
      matched_tokens = sum(
          1 for t in tokens if t in item["norm_ko"] or t in item["norm_en"]
      )
      match_weight += (matched_tokens / len(tokens)) * 0.5

    if compact_q and item["compact_ko"]:
      ratio = SequenceMatcher(None, compact_q, item["compact_ko"]).ratio()
      match_weight += ratio * 0.35

    if match_weight >= 0.4:
      results.append({
          "code": item["code"],
          "name_ko": item["name_ko"],
          "name_en": item["name_en"],
      })

  results.sort(key=lambda x: (x["code"].upper(), x["name_ko"]))

  if limit is not None:
    return results[:limit]
  return results
```

### 4-7. `D:\hong\project\webpython\diagnosis\views.py`
화면별(`upload`, `encrypt`, `codes`) 폼과 뷰를 구성합니다.

```python
import re
from django import forms
from django.core.paginator import Paginator
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_http_methods
from .services.csv_code_matcher import (
    load_diagnosis_codes_from_csv,
    search_diagnosis_codes,
)
from .services.pdf_encryptor import encrypt_uploaded_pdf
from .services.pdf_extractor import (
    PdfInvalidPasswordError,
    PdfPasswordRequiredError,
    extract_text_from_uploaded_pdf,
)

ALLOWED_PER_PAGE = {10, 20, 50, 100}


# =====================================================================
# [화면 1] PDF 텍스트 추출 (/upload/) - 폼 & 뷰
# =====================================================================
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


# =====================================================================
# [화면 2] PDF 암호화 (/encrypt/) - 폼, 파일명 헬퍼 & 뷰
# =====================================================================
class PdfEncryptForm(forms.Form):
  pdf_file = forms.FileField(label="암호화할 PDF")
  pdf_password = forms.CharField(
      label="설정할 비밀번호",
      min_length=1,
      widget=forms.PasswordInput(
          attrs={"placeholder": "열람 시 입력할 비밀번호"}
      ),
  )


def _build_safe_encrypted_filename(original_name: str) -> str:
  base = (
      original_name[:-4] if original_name.lower().endswith(".pdf") else original_name
  )
  safe_base = re.sub(r'[\\/:*?"<>|]+', "_", base).strip() or "document"
  return f"{safe_base}_encrypted.pdf"


@require_http_methods(["GET", "POST"])
def encrypt_diagnosis_pdf(request):
  if request.method == "POST":
    form = PdfEncryptForm(request.POST, request.FILES)
    if not form.is_valid():
      first_error = (
          next(iter(form.errors.values()))[0]
          if form.errors
          else "입력값을 확인해 주세요."
      )
      return render(
          request,
          "encrypt.html",
          {"form": form, "error_message": first_error},
          status=400,
      )

    uploaded_file = form.cleaned_data["pdf_file"]
    password = form.cleaned_data["pdf_password"]

    if not uploaded_file.name.lower().endswith(".pdf"):
      return render(
          request,
          "encrypt.html",
          {"form": form, "error_message": "PDF 형식(.pdf)만 업로드할 수 있습니다."},
          status=400,
      )

    try:
      encrypted_bytes = encrypt_uploaded_pdf(
          uploaded_file, user_password=password
      )
      download_name = _build_safe_encrypted_filename(uploaded_file.name)

      response = HttpResponse(encrypted_bytes, content_type="application/pdf")
      response["Content-Disposition"] = f'attachment; filename="{download_name}"'
      return response
    except ValueError as e:
      return render(
          request,
          "encrypt.html",
          {"form": form, "error_message": str(e)},
          status=400,
      )
    except Exception:
      return render(
          request,
          "encrypt.html",
          {"form": form, "error_message": "PDF 암호화 중 오류가 발생했습니다."},
          status=500,
      )

  form = PdfEncryptForm()
  return render(request, "encrypt.html", {"form": form})


# =====================================================================
# [화면 3] 진단코드 조회 (/codes/) - 뷰 & 페이징
# =====================================================================
@require_http_methods(["GET"])
def codes_lookup(request):
  query = (request.GET.get("q") or "").strip()
  page_number = request.GET.get("page") or 1

  try:
    per_page = int(request.GET.get("per_page") or 20)
  except ValueError:
    per_page = 20
  if per_page not in ALLOWED_PER_PAGE:
    per_page = 20

  matched_items = []
  error_message = None
  total_loaded = 0

  try:
    total_loaded = len(load_diagnosis_codes_from_csv())
    if query:
      matched_items = search_diagnosis_codes(query)
  except FileNotFoundError as e:
    error_message = str(e)
  except UnicodeDecodeError:
    error_message = (
        "CSV 파일 인코딩 읽기에 실패했습니다. 파일 인코딩(cp949 / utf-8-sig)을"
        " 확인해 주세요."
    )
  except Exception:
    error_message = "진단코드 CSV 조회 중 오류가 발생했습니다."

  paginator = Paginator(matched_items, per_page)
  page_obj = paginator.get_page(page_number)

  current = page_obj.number
  total_pages = paginator.num_pages
  start_page = max(1, current - 2)
  end_page = min(total_pages, current + 2)
  page_range = range(start_page, end_page + 1)

  return render(
      request,
      "codes.html",
      {
          "query": query,
          "page_obj": page_obj,
          "paginator": paginator,
          "page_range": page_range,
          "per_page": per_page,
          "error_message": error_message,
          "total_loaded": total_loaded,
      },
  )
```

### 4-8. 템플릿 파일 (`base.html`, `upload.html`, `encrypt.html`, `codes.html`)
`diagnosis/templates/` 폴더에 좌측 메뉴와 공통 폼 크기를 맞춘 템플릿을 배치합니다.

#### `D:\hong\project\webpython\diagnosis\templates\base.html`
```html
<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{% block title %}진단서 PDF 도구{% endblock %}</title>
  <link
    href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css"
    rel="stylesheet"
    integrity="sha384-QWTKZyjpPEjISv5WaRU9OFeRpok6YctnYmDr5pNlyT2bRjXh0JMhjY6hW+ALEwIH"
    crossorigin="anonymous"
  />
  <style>
    body {
      background-color: #f4f6f9;
      min-height: 100vh;
    }
    .app-container {
      max-width: 860px;
    }
    .form-card-unified {
      min-height: 290px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }
    #result {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
      font-size: 0.92rem;
      line-height: 1.55;
      resize: vertical;
    }
  </style>
  {% block extra_style %}{% endblock %}
</head>
<body>
  <div class="offcanvas offcanvas-start" tabindex="-1" id="leftMenu" aria-labelledby="leftMenuLabel" style="width: 260px;">
    <div class="offcanvas-header border-bottom">
      <h5 class="offcanvas-title fw-bold" id="leftMenuLabel">메뉴</h5>
      <button type="button" class="btn-close" data-bs-dismiss="offcanvas" aria-label="닫기"></button>
    </div>
    <div class="offcanvas-body p-2">
      <div class="list-group list-group-flush">
        <a
          href="{% url 'upload_diagnosis_pdf' %}"
          class="list-group-item list-group-item-action rounded-2 border-0 py-2 px-3 mb-1 {% if request.resolver_match.url_name == 'upload_diagnosis_pdf' %}active fw-semibold{% endif %}"
        >
          PDF 텍스트 추출
        </a>
        <a
          href="{% url 'encrypt_diagnosis_pdf' %}"
          class="list-group-item list-group-item-action rounded-2 border-0 py-2 px-3 mb-1 {% if request.resolver_match.url_name == 'encrypt_diagnosis_pdf' %}active fw-semibold{% endif %}"
        >
          PDF 암호화
        </a>
        <a
          href="{% url 'codes_lookup' %}"
          class="list-group-item list-group-item-action rounded-2 border-0 py-2 px-3 mb-1 {% if request.resolver_match.url_name == 'codes_lookup' %}active fw-semibold{% endif %}"
        >
          진단코드 조회
        </a>
      </div>
    </div>
  </div>

  <div class="container py-5 app-container">
    <div class="d-flex align-items-center justify-content-between mb-3">
      <button
        class="btn btn-white bg-white border shadow-sm btn-sm px-3"
        type="button"
        data-bs-toggle="offcanvas"
        data-bs-target="#leftMenu"
        aria-controls="leftMenu"
      >
        ☰ 메뉴
      </button>
      <span class="text-muted small">{% block page_badge %}{% endblock %}</span>
    </div>

    {% block content %}{% endblock %}
  </div>

  <script
    src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"
    integrity="sha384-YvpcrYf0tY3lHB60NNkmXc5s9fDVZLESaAA55NDzOxhy9GkcIdslK1eN7N6jIeHz"
    crossorigin="anonymous"
  ></script>
  {% block extra_script %}{% endblock %}
</body>
</html>
```

#### `D:\hong\project\webpython\diagnosis\templates\upload.html`
```html
{% extends "base.html" %}

{% block title %}진단서 PDF 텍스트 추출{% endblock %}
{% block page_badge %}PDF Text Extractor{% endblock %}

{% block content %}
  <div class="card shadow-sm border-0 rounded-3 mb-4 form-card-unified">
    <div class="card-body p-4 d-flex flex-column justify-content-between">
      <div>
        <div class="mb-3">
          <h1 class="h4 fw-bold mb-1">진단서 PDF 텍스트 추출</h1>
          <p class="text-muted small mb-0">
            PDF 파일을 업로드하면 서버에 저장하지 않고 텍스트만 추출합니다.
          </p>
        </div>

        <form id="pdf-form" method="post" enctype="multipart/form-data" novalidate>
          {% csrf_token %}

          <div class="mb-3">
            <label for="id_pdf_file" class="form-label fw-semibold">진단서 PDF 파일</label>
            <input
              type="file"
              class="form-control"
              id="id_pdf_file"
              name="pdf_file"
              accept=".pdf,application/pdf"
              required
            />
          </div>

          <div id="password-box" class="mb-3 p-3 bg-light border rounded-2" style="display: none;">
            <label for="id_pdf_password" class="form-label fw-semibold text-warning-emphasis">
              PDF 비밀번호
            </label>
            <input
              type="password"
              class="form-control"
              id="id_pdf_password"
              name="pdf_password"
              placeholder="암호화된 PDF 비밀번호를 입력하세요"
              autocomplete="off"
            />
            <div class="form-text">
              암호가 설정된 PDF입니다. 비밀번호 입력 후 다시 [텍스트 추출]을 눌러 주세요.
            </div>
          </div>

          <div class="d-flex align-items-center gap-2">
            <button type="submit" id="submit-btn" class="btn btn-primary px-4">
              <span id="submit-spinner" class="spinner-border spinner-border-sm me-1 d-none" role="status" aria-hidden="true"></span>
              <span id="submit-text">텍스트 추출</span>
            </button>
            <button type="button" id="reset-btn" class="btn btn-outline-secondary">
              초기화
            </button>
          </div>
        </form>
      </div>

      <div id="message" class="alert alert-warning mt-3 mb-0 d-none" role="alert"></div>
    </div>
  </div>

  <div class="card shadow-sm border-0 rounded-3">
    <div class="card-header bg-white py-3 px-4 d-flex align-items-center justify-content-between">
      <div>
        <h2 class="h6 fw-bold mb-0">추출된 텍스트</h2>
        <small id="file-meta" class="text-muted"></small>
      </div>
      <button
        type="button"
        id="copy-btn"
        class="btn btn-sm btn-outline-primary"
        disabled
      >
        텍스트 복사
      </button>
    </div>
    <div class="card-body p-4">
      <textarea
        id="result"
        class="form-control"
        rows="14"
        readonly
        placeholder="추출된 진단서 텍스트가 여기에 표시됩니다."
      ></textarea>
    </div>
  </div>
{% endblock %}

{% block extra_script %}
  <script>
    const form = document.getElementById("pdf-form");
    const fileInput = document.getElementById("id_pdf_file");
    const passwordBox = document.getElementById("password-box");
    const passwordInput = document.getElementById("id_pdf_password");
    const submitBtn = document.getElementById("submit-btn");
    const submitSpinner = document.getElementById("submit-spinner");
    const submitText = document.getElementById("submit-text");
    const resetBtn = document.getElementById("reset-btn");
    const messageEl = document.getElementById("message");
    const resultEl = document.getElementById("result");
    const copyBtn = document.getElementById("copy-btn");
    const fileMetaEl = document.getElementById("file-meta");

    function setLoading(isLoading) {
      submitBtn.disabled = isLoading;
      resetBtn.disabled = isLoading;
      submitSpinner.classList.toggle("d-none", !isLoading);
      submitText.textContent = isLoading ? "추출 중..." : "텍스트 추출";
    }

    function showMessage(text, type = "warning") {
      messageEl.className = `alert alert-${type} mt-3 mb-0`;
      messageEl.textContent = text;
      messageEl.classList.remove("d-none");
    }

    function hideMessage() {
      messageEl.classList.add("d-none");
      messageEl.textContent = "";
    }

    function syncCopyButton() {
      copyBtn.disabled = !resultEl.value.trim();
    }

    fileInput.addEventListener("change", () => {
      passwordInput.value = "";
      passwordBox.style.display = "none";
      hideMessage();
    });

    resetBtn.addEventListener("click", () => {
      form.reset();
      passwordInput.value = "";
      passwordBox.style.display = "none";
      hideMessage();
      resultEl.value = "";
      fileMetaEl.textContent = "";
      copyBtn.textContent = "텍스트 복사";
      syncCopyButton();
    });

    copyBtn.addEventListener("click", async () => {
      const text = resultEl.value;
      if (!text) return;

      try {
        if (navigator.clipboard && window.isSecureContext) {
          await navigator.clipboard.writeText(text);
        } else {
          resultEl.focus();
          resultEl.select();
          document.execCommand("copy");
          window.getSelection()?.removeAllRanges();
        }
        const prevLabel = copyBtn.textContent;
        copyBtn.textContent = "복사됨!";
        copyBtn.classList.replace("btn-outline-primary", "btn-success");
        setTimeout(() => {
          copyBtn.textContent = prevLabel || "텍스트 복사";
          copyBtn.classList.replace("btn-success", "btn-outline-primary");
        }, 1500);
      } catch (err) {
        showMessage("클립보드 복사에 실패했습니다. 텍스트 영역을 직접 선택해 복사해 주세요.", "danger");
      }
    });

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      hideMessage();
      resultEl.value = "";
      fileMetaEl.textContent = "";
      syncCopyButton();

      if (!fileInput.files || fileInput.files.length === 0) {
        showMessage("PDF 파일을 먼저 선택해 주세요.", "warning");
        fileInput.focus();
        return;
      }

      setLoading(true);
      try {
        const formData = new FormData(form);
        const res = await fetch(form.action || window.location.pathname, {
          method: "POST",
          body: formData,
        });
        const data = await res.json();

        if (data.status === "password_required") {
          passwordBox.style.display = "block";
          passwordInput.focus();
          showMessage(
            data.message || "비밀번호가 설정된 PDF입니다. 비밀번호를 입력한 뒤 다시 시도해 주세요.",
            "warning"
          );
          return;
        }

        if (!res.ok || data.error) {
          if (data.status === "invalid_password") {
            passwordBox.style.display = "block";
            passwordInput.focus();
          }
          showMessage(data.error || "처리 중 오류가 발생했습니다.", "danger");
          return;
        }

        passwordBox.style.display = "none";
        resultEl.value = data.extracted_text || "";
        if (data.filename) {
          fileMetaEl.textContent = `파일명: ${data.filename}`;
        }
        syncCopyButton();
      } catch (err) {
        showMessage("서버와 통신하는 중 오류가 발생했습니다.", "danger");
      } finally {
        setLoading(false);
      }
    });
  </script>
{% endblock %}
```

#### `D:\hong\project\webpython\diagnosis\templates\encrypt.html`
```html
{% extends "base.html" %}

{% block title %}진단서 PDF 암호화{% endblock %}
{% block page_badge %}PDF Encryptor{% endblock %}

{% block content %}
  <div class="card shadow-sm border-0 rounded-3 form-card-unified">
    <div class="card-body p-4 d-flex flex-column justify-content-between">
      <div>
        <div class="mb-3">
          <h1 class="h4 fw-bold mb-1">진단서 PDF 암호화</h1>
          <p class="text-muted small mb-0">
            PDF 파일에 비밀번호(AES-256)를 설정한 뒤 암호화된 파일을 다운로드합니다.
          </p>
        </div>

        <form id="encrypt-form" method="post" enctype="multipart/form-data" novalidate>
          {% csrf_token %}

          <div class="mb-3">
            <label for="id_pdf_file" class="form-label fw-semibold">암호화할 PDF 파일</label>
            <input
              type="file"
              class="form-control"
              id="id_pdf_file"
              name="pdf_file"
              accept=".pdf,application/pdf"
              required
            />
          </div>

          <div class="mb-3">
            <label for="id_pdf_password" class="form-label fw-semibold">설정할 비밀번호</label>
            <div class="input-group">
              <input
                type="password"
                class="form-control"
                id="id_pdf_password"
                name="pdf_password"
                placeholder="열람 시 입력할 비밀번호"
                autocomplete="off"
                required
              />
              <button
                type="button"
                class="btn btn-outline-secondary"
                id="toggle-pw-btn"
              >
                보기
              </button>
            </div>
          </div>

          <div class="d-flex align-items-center gap-2">
            <button type="submit" id="encrypt-btn" class="btn btn-primary px-4">
              암호화 및 다운로드
            </button>
            <button type="button" id="encrypt-reset-btn" class="btn btn-outline-secondary">
              초기화
            </button>
          </div>
        </form>
      </div>

      {% if error_message %}
        <div id="encrypt-error" class="alert alert-danger mt-3 mb-0" role="alert">
          {{ error_message }}
        </div>
      {% else %}
        <div id="encrypt-error" class="alert alert-danger mt-3 mb-0 d-none" role="alert"></div>
      {% endif %}
    </div>
  </div>
{% endblock %}

{% block extra_script %}
  <script>
    const encryptForm = document.getElementById("encrypt-form");
    const encFileInput = document.getElementById("id_pdf_file");
    const encPwInput = document.getElementById("id_pdf_password");
    const togglePwBtn = document.getElementById("toggle-pw-btn");
    const encResetBtn = document.getElementById("encrypt-reset-btn");
    const encErrorEl = document.getElementById("encrypt-error");

    togglePwBtn.addEventListener("click", () => {
      const isPassword = encPwInput.type === "password";
      encPwInput.type = isPassword ? "text" : "password";
      togglePwBtn.textContent = isPassword ? "숨기기" : "보기";
    });

    encResetBtn.addEventListener("click", () => {
      encryptForm.reset();
      encPwInput.type = "password";
      togglePwBtn.textContent = "보기";
      encErrorEl.classList.add("d-none");
      encErrorEl.textContent = "";
    });
  </script>
{% endblock %}
```

#### `D:\hong\project\webpython\diagnosis\templates\codes.html`
```html
{% extends "base.html" %}

{% block title %}진단코드 조회{% endblock %}
{% block page_badge %}KCD Code Lookup (CSV){% endblock %}

{% block content %}
  <div class="card shadow-sm border-0 rounded-3 mb-4 form-card-unified">
    <div class="card-body p-4 d-flex flex-column justify-content-between">
      <div>
        <div class="d-flex align-items-start justify-content-between gap-3 mb-3">
          <div>
            <h1 class="h4 fw-bold mb-1">진단코드(KCD) 조회</h1>
            <p class="text-muted small mb-0">
              상병기호, 한글 진단명, 영문 진단명으로 후보 코드를 검색하고 상병기호 순으로 정렬합니다.
            </p>
          </div>
          <span class="badge text-bg-light border text-secondary text-nowrap">
            로드됨: {{ total_loaded }}건
          </span>
        </div>

        {% if error_message %}
          <div class="alert alert-danger mb-3" role="alert">
            {{ error_message }}
          </div>
        {% endif %}

        <form method="get" action="{% url 'codes_lookup' %}">
          <div class="row g-2 mb-3">
            <div class="col-sm-9">
              <label for="id_query" class="form-label fw-semibold">검색어 (상병기호 또는 진단명)</label>
              <input
                type="text"
                class="form-control"
                id="id_query"
                name="q"
                value="{{ query }}"
                placeholder="예: A00, 급성 충수염, 본태성 고혈압"
                autofocus
              />
            </div>
            <div class="col-sm-3">
              <label for="id_per_page" class="form-label fw-semibold">페이지당 건수</label>
              <select class="form-select" id="id_per_page" name="per_page">
                <option value="10" {% if per_page == 10 %}selected{% endif %}>10건</option>
                <option value="20" {% if per_page == 20 %}selected{% endif %}>20건</option>
                <option value="50" {% if per_page == 50 %}selected{% endif %}>50건</option>
                <option value="100" {% if per_page == 100 %}selected{% endif %}>100건</option>
              </select>
            </div>
          </div>

          <div class="d-flex align-items-center gap-2">
            <button type="submit" class="btn btn-primary px-4">검색</button>
            <a href="{% url 'codes_lookup' %}" class="btn btn-outline-secondary">초기화</a>
          </div>
        </form>
      </div>
    </div>
  </div>

  <div class="card shadow-sm border-0 rounded-3">
    <div class="card-header bg-white py-3 px-4 d-flex flex-wrap align-items-center justify-content-between gap-2">
      <h2 class="h6 fw-bold mb-0">검색 결과 (상병기호순)</h2>
      {% if query %}
        <span class="text-muted small">
          총 <strong>{{ paginator.count }}</strong>건
          {% if paginator.count > 0 %}
            ({{ page_obj.start_index }}~{{ page_obj.end_index }}건 표시 · {{ page_obj.number }} / {{ paginator.num_pages }} 페이지)
          {% endif %}
        </span>
      {% endif %}
    </div>

    <div class="card-body p-0">
      {% if not query %}
        <div class="p-4 text-muted small">
          상병기호나 진단명을 입력하고 <strong>검색</strong>을 눌러 주세요.
        </div>
      {% elif page_obj.object_list %}
        <div class="table-responsive">
          <table class="table table-hover align-middle mb-0">
            <thead class="table-light">
              <tr>
                <th style="width: 130px;">상병기호</th>
                <th>한글명</th>
                <th>영문명</th>
              </tr>
            </thead>
            <tbody>
              {% for item in page_obj.object_list %}
                <tr>
                  <td class="fw-semibold text-primary">{{ item.code }}</td>
                  <td>{{ item.name_ko }}</td>
                  <td class="text-muted small">{{ item.name_en }}</td>
                </tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      {% else %}
        <div class="p-4 text-muted small">
          "<strong>{{ query }}</strong>"에 대한 일치 항목이 없습니다.
        </div>
      {% endif %}
    </div>

    {% if query and paginator.num_pages > 1 %}
      <div class="card-footer bg-white py-3 px-4">
        <nav aria-label="검색 결과 페이지 이동">
          <ul class="pagination pagination-sm justify-content-center mb-0">
            <li class="page-item {% if not page_obj.has_previous %}disabled{% endif %}">
              {% if page_obj.has_previous %}
                <a class="page-link" href="?q={{ query|urlencode }}&per_page={{ per_page }}&page={{ page_obj.previous_page_number }}">이전</a>
              {% else %}
                <span class="page-link">이전</span>
              {% endif %}
            </li>

            {% for p in page_range %}
              <li class="page-item {% if p == page_obj.number %}active{% endif %}">
                <a class="page-link" href="?q={{ query|urlencode }}&per_page={{ per_page }}&page={{ p }}">{{ p }}</a>
              </li>
            {% endfor %}

            <li class="page-item {% if not page_obj.has_next %}disabled{% endif %}">
              {% if page_obj.has_next %}
                <a class="page-link" href="?q={{ query|urlencode }}&per_page={{ per_page }}&page={{ page_obj.next_page_number }}">다음</a>
              {% else %}
                <span class="page-link">다음</span>
              {% endif %}
            </li>
          </ul>
        </nav>
      </div>
    {% endif %}
  </div>
{% endblock %}
```

---

## 5단계: 상병마스터 CSV 배치 및 서버 실행

공공데이터포털 또는 HIRA에서 내려받은 상병마스터 CSV 파일(`diagnosis_data_20260331.csv`)을 프로젝트 루트(`D:\hong\project\webpython\`)에 둔 뒤 서버를 실행합니다.

```powershell
# 1) 기본 DB 마이그레이션 (최초 1회)
python manage.py migrate

# 2) 개발 서버 실행
python manage.py runserver 127.0.0.1:8001
```

---

## 6단계: 화면 접속 및 테스트

* PDF 텍스트 추출: `http://127.0.0.1:8001/upload/`
* PDF 암호화: `http://127.0.0.1:8001/encrypt/`
* 진단코드 조회: `http://127.0.0.1:8001/codes/`

---

## 7단계: 최종 패키지 및 폴더 구조

```text
D:\hong\project\webpython\
├── venv\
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
│   ├── services\
│   │   ├── __init__.py
│   │   ├── csv_code_matcher.py
│   │   ├── pdf_encryptor.py
│   │   └── pdf_extractor.py
│   └── templates\
│       ├── base.html
│       ├── encrypt.html
│       ├── upload.html
│       └── codes.html
├── diagnosis_data_20260331.csv
├── .gitignore
├── manage.py
└── README.md
```