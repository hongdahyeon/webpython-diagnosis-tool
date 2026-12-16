import re
from django import forms
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_http_methods
from .services.pdf_encryptor import encrypt_uploaded_pdf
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