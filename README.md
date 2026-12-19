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

## 3단계: 상병마스터 CSV 배치 및 서버 실행

공공데이터포털 또는 HIRA에서 내려받은 상병마스터 CSV 파일(`diagnosis_data_20260331.csv`)을 프로젝트 루트(`D:\hong\project\webpython\`)에 둔 뒤 서버를 실행합니다.

```powershell
# 1) 기본 DB 마이그레이션 (최초 1회)
python manage.py migrate

# 2) 개발 서버 실행
python manage.py runserver 127.0.0.1:8001
```

---

## 4단계: hosts 설정
``C:\Windows\System32\drivers\etc\hosts`` 파일에다가 다음 코드를 추가한다.
``` bash
127.0.0.1   diagnosis-tool
```

---

## 5단계: 화면 접속 및 테스트
* 메인: `http://diagnosis-tool:8001/`
* PDF 텍스트 추출: `http://127.0.0.1:8001/upload/`
* PDF 암호화: `http://127.0.0.1:8001/encrypt/`
* 진단코드 조회: `http://127.0.0.1:8001/codes/`