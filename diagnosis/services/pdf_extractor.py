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