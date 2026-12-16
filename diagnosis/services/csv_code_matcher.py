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

    # 1) 상병기호 직접 일치 / 접두어 일치
    if q_upper == item["code_upper"]:
      match_weight += 1.5
    elif item["code_upper"].startswith(q_upper) and len(q_upper) >= 2:
      match_weight += 1.0

    # 2) 한글명 / 영문명 포함 및 일치
    if compact_q and compact_q == item["compact_ko"]:
      match_weight += 1.2
    elif compact_q and (
        compact_q in item["compact_ko"]
        or compact_q in item["compact_en"]
        or (item["compact_ko"] and item["compact_ko"] in compact_q)
    ):
      match_weight += 0.75

    # 3) 토큰 매칭 비율
    if tokens:
      matched_tokens = sum(
          1 for t in tokens if t in item["norm_ko"] or t in item["norm_en"]
      )
      match_weight += (matched_tokens / len(tokens)) * 0.5

    # 4) 문자열 유사도 보조
    if compact_q and item["compact_ko"]:
      ratio = SequenceMatcher(None, compact_q, item["compact_ko"]).ratio()
      match_weight += ratio * 0.35

    if match_weight >= 0.4:
      results.append({
          "code": item["code"],
          "name_ko": item["name_ko"],
          "name_en": item["name_en"],
      })

  # 상병기호 기준 오름차순 정렬
  results.sort(key=lambda x: (x["code"].upper(), x["name_ko"]))

  if limit is not None:
    return results[:limit]
  return results