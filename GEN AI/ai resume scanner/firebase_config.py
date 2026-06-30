"""
Firebase configuration for the AI Resume Scanner.
Uses Pyrebase4 (Firebase REST wrapper) so authentication works
entirely from the Streamlit Python backend — no JS SDK needed.
"""

import pyrebase

# Your Firebase web app config
firebaseConfig = {
    "apiKey": "AIzaSyDXPeZYVK4ta1ZF2sVR7RrcZM3rDl2q8ws",
    "authDomain": "resumeanalyser-cee91.firebaseapp.com",
    "projectId": "resumeanalyser-cee91",
    "storageBucket": "resumeanalyser-cee91.firebasestorage.app",
    "messagingSenderId": "67712816237",
    "appId": "1:67712816237:web:85a71667c5151f3b171b64",
    # Pyrebase requires this key even if you don't use Realtime Database.
    # If you set one up, paste its URL here, e.g.:
    # "https://resumeanalyser-cee91-default-rtdb.firebaseio.com"
    "databaseURL": "",
}

firebase = pyrebase.initialize_app(firebaseConfig)
auth = firebase.auth()
