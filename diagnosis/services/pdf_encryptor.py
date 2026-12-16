import io
from django.core.files.uploadedfile import UploadedFile
from pypdf import PdfReader, PdfWriter


def encrypt_uploaded_pdf(
    uploaded_file: UploadedFile,
    user_password: str,
    owner_password: str | None = None,
) -> bytes:
  if not user_password:
    raise ValueError("암호화할 비밀번호를 입력해 주세요.")

  file_bytes = uploaded_file.read()
  reader = PdfReader(io.BytesIO(file_bytes))

  if reader.is_encrypted:
    raise ValueError("이미 암호화된 PDF 파일입니다.")

  if len(reader.pages) == 0:
    raise ValueError("페이지가 없는 빈 PDF 파일입니다.")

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

  output_buffer = io.BytesIO()
  writer.write(output_buffer)
  return output_buffer.getvalue()