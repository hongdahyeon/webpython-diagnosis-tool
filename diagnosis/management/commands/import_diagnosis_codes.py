import csv
import re
import time
from django.core.management.base import BaseCommand
from diagnosis.services.firebase_client import get_firestore_client


def clean_str(val) -> str:
  return (val or "").strip()


def get_last_imported_row_number(collection) -> int:
  """Firestore에서 'row_000123' 형식 문서 중 가장 큰 행 번호를 조회합니다."""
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
        help=(
            "이번 실행에서 적재할 최대 건수 (기본값: 10000, 0이면 끝까지)"
        ),
    )
    parser.add_argument(
        "--skip",
        type=int,
        default=None,
        help="앞에서 건너뛸 유효 데이터 행 수 (지정하지 않으면 --resume 따름)",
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