from pypdf import PdfReader, PdfWriter


def encrypt_pdf(
    input_path: str,
    output_path: str,
    user_password: str,
    owner_password: str | None = None,
) -> None:
  reader = PdfReader(input_path)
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

  with open(output_path, "wb") as f:
    writer.write(f)

  print(f"암호화 완료: {output_path} (비밀번호: {user_password})")


if __name__ == "__main__":
  encrypt_pdf(
      input_path="sample_pdf.pdf",  # D:\hong\project\webpython 안에 둔 원본 PDF 파일명
      output_path="sample_locked.pdf",  # 생성될 암호화 PDF 파일명
      user_password="1234",  # 원하는 비밀번호
  )