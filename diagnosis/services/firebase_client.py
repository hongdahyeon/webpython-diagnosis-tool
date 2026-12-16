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