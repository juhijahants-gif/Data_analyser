"""
Firebase configuration for the AI Data Analysis Tool.
Uses Pyrebase4 (Firebase REST wrapper) so authentication works
entirely from the Streamlit Python backend — no JS SDK needed.
"""

import pyrebase

firebaseConfig = {
    "apiKey": "AIzaSyDfCuynNWDij5nR2CwPW1slQSrdUsFADOo",
    "authDomain": "dataanalyser-de16b.firebaseapp.com",
    "projectId": "dataanalyser-de16b",
    "storageBucket": "dataanalyser-de16b.firebasestorage.app",
    "messagingSenderId": "368075892548",
    "appId": "1:368075892548:web:d9d0c12fc08468cd539911",
    # Pyrebase requires this key even if you don't use Realtime Database.
    # If you set one up, paste its URL here, e.g.:
    # "https://dataanalyser-de16b-default-rtdb.firebaseio.com"
    "databaseURL": "",
}

firebase = pyrebase.initialize_app(firebaseConfig)
auth = firebase.auth()