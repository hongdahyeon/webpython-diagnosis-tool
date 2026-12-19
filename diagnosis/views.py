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
# [화면 0] 메인 홈 대시보드
# =====================================================================
@require_http_methods(["GET"])
def home_dashboard(request):
  total_loaded = 0
  csv_ready = False

  try:
    total_loaded = len(load_diagnosis_codes_from_csv())
    csv_ready = True
  except Exception:
    csv_ready = False

  return render(
      request,
      "home.html",
      {
          "total_loaded": total_loaded,
          "csv_ready": csv_ready,
      },
  )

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