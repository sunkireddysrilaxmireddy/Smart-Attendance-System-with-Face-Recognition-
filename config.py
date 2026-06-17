import os

class Config:
    # Secret key for session signing
    SECRET_KEY = os.environ.get('SECRET_KEY', 'smart_attendance_secret_key_129481204')
    
    # Database Configuration (MySQL)
    DB_HOST = os.environ.get('DB_HOST', 'localhost')
    DB_USER = os.environ.get('DB_USER', 'root')
    DB_PASSWORD = os.environ.get('DB_PASSWORD', 'root')
    DB_NAME = os.environ.get('DB_NAME', 'smart_attendance_db')
    DB_PORT = int(os.environ.get('DB_PORT', 3306))
    DB_CHARSET = os.environ.get('DB_CHARSET', 'utf8')
    
    # Upload Configurations
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads', 'faces')
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}
    
    # Face Recognition Confidence Threshold
    # lower means more strict matching (e.g., 0.5), higher means more loose matching (e.g., 0.7)
    FACE_MATCH_TOLERANCE = 0.55
