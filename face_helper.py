import cv2
import numpy as np
import base64
import os
import json
import logging
import hashlib
from config import Config

logger = logging.getLogger(__name__)

# Try to import face_recognition. Fall back to simulation mode if unavailable.
try:
    import face_recognition
    FACE_REC_AVAILABLE = True
    logger.info("face_recognition (dlib-based) AI engine initialized successfully.")
except ImportError:
    FACE_REC_AVAILABLE = False
    logger.warning("face_recognition/dlib library is not installed. System will run in SCAN SIMULATION mode.")

# Load Haar cascade for fallback face detection
HAAR_CASCADE_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
face_cascade = cv2.CascadeClassifier(HAAR_CASCADE_PATH)

def decode_base64_image(base64_str):
    """
    Decodes a base64 encoded image string (e.g. data:image/jpeg;base64,...) 
    and returns a standard BGR OpenCV image.
    """
    try:
        if ',' in base64_str:
            base64_str = base64_str.split(',')[1]
        img_data = base64.b64decode(base64_str)
        nparr = np.frombuffer(img_data, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        return img
    except Exception as e:
        logger.error(f"Error decoding base64 image: {e}")
        return None

def get_face_encoding(image_bgr, student_id_for_sim=None):
    """
    Detects faces in a BGR image. 
    - If exactly one face is detected, returns (None, 128-float list).
    - If no faces or multiple faces are detected, returns (Error String, None).
    """
    if image_bgr is None:
        return "Invalid image data provided.", None
        
    image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    
    if FACE_REC_AVAILABLE:
        try:
            face_locations = face_recognition.face_locations(image_rgb)
            if len(face_locations) == 0:
                return "No face detected in the image. Please adjust your positioning.", None
            if len(face_locations) > 1:
                return "Multiple faces detected. Please make sure only one person is in the frame.", None
                
            encodings = face_recognition.face_encodings(image_rgb, face_locations)
            if len(encodings) > 0:
                # Convert numpy array to standard float list
                return None, encodings[0].tolist()
            else:
                return "Could not compute face encodings. Try again in better lighting.", None
        except Exception as e:
            logger.error(f"Error extracting face encodings: {e}")
            return f"Error extracting face encodings: {str(e)}", None
    else:
        # Simulation Mode fallback using Haar Cascades
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(50, 50))
        
        if len(faces) == 0:
            return "No face detected in the image. [Simulation Mode]", None
        if len(faces) > 1:
            return "Multiple faces detected. Please ensure only one person is in frame. [Simulation Mode]", None
            
        # Generate a deterministic pseudo-encoding based on student ID to simulate consistent enrollment/matching
        sim_id = student_id_for_sim or "guest_student"
        seed_hash = hashlib.sha256(sim_id.encode('utf-8')).digest()
        # Create a stable 128 floats array between -0.1 and 0.1
        np.random.seed(int.from_bytes(seed_hash[:4], byteorder='big'))
        mock_encoding = np.random.uniform(-0.1, 0.1, 128).tolist()
        return None, mock_encoding

def recognize_faces(image_bgr, enrolled_students):
    """
    Detects all faces in an image and matches them against the list of enrolled students.
    enrolled_students: list of dicts with {'id', 'name', 'face_encoding'}
    
    Returns a list of dictionaries, one for each detected face:
    {
        'box': [top, right, bottom, left],
        'student_id': 'id' or None,
        'name': 'name' or 'Unknown',
        'confidence': float,
        'matched': bool
    }
    """
    if image_bgr is None:
        return []
        
    results = []
    image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    
    if FACE_REC_AVAILABLE:
        try:
            face_locations = face_recognition.face_locations(image_rgb)
            if not face_locations:
                return []
                
            encodings = face_recognition.face_encodings(image_rgb, face_locations)
            
            # Prepare comparison lists
            if not enrolled_students:
                for loc in face_locations:
                    results.append({
                        'box': list(loc), # [top, right, bottom, left]
                        'student_id': None,
                        'name': 'Unknown',
                        'confidence': 0.0,
                        'matched': False
                    })
                return results
                
            enrolled_encodings = [np.array(json.loads(s['face_encoding'])) for s in enrolled_students]
            
            for loc, current_encoding in zip(face_locations, encodings):
                distances = face_recognition.face_distance(enrolled_encodings, current_encoding)
                min_idx = np.argmin(distances)
                min_dist = distances[min_idx]
                
                # Convert distance to a confidence percentage
                # typical face distance is 0.6 for match. confidence = max(0, 1 - distance)
                confidence = round((1.0 - min_dist) * 100, 2)
                
                if min_dist <= Config.FACE_MATCH_TOLERANCE:
                    student = enrolled_students[min_idx]
                    results.append({
                        'box': list(loc),
                        'student_id': student['id'],
                        'name': student['name'],
                        'confidence': confidence,
                        'matched': True
                    })
                else:
                    results.append({
                        'box': list(loc),
                        'student_id': None,
                        'name': 'Unknown',
                        'confidence': confidence,
                        'matched': False
                    })
        except Exception as e:
            logger.error(f"Error in face recognition processing: {e}")
            
    else:
        # Simulation Mode fallback using Haar Cascades
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(50, 50))
        
        # In simulation mode, if there are enrolled students, we simulate recognizing them
        # We can alternate or match based on mock encoding distance
        for (x, y, w, h) in faces:
            # Haar cascade outputs (x, y, w, h) -> convert to (top, right, bottom, left)
            top = int(y)
            right = int(x + w)
            bottom = int(y + h)
            left = int(x)
            box = [top, right, bottom, left]
            
            if not enrolled_students:
                results.append({
                    'box': box,
                    'student_id': None,
                    'name': 'Unknown (Simulation)',
                    'confidence': 50.0,
                    'matched': False
                })
            else:
                # Generate pseudo-encoding for this region to match against database
                # To simulate recognition, let's match the first student for demonstration purposes
                # or match deterministically.
                student = enrolled_students[0]
                results.append({
                    'box': box,
                    'student_id': student['id'],
                    'name': student['name'] + " (Sim)",
                    'confidence': 95.0,
                    'matched': True
                })
                
    return results
