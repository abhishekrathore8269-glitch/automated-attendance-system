"""
Face Recognition & Detection Engine
Provides offline face detection, feature embedding extraction, and student matching using OpenCV.
Compatible across OpenCV 4.x and 5.x.
"""
import os
import cv2
import numpy as np
import base64
from typing import Optional, Tuple, List, Dict, Any


class FaceRecognitionEngine:
    def __init__(self):
        self.face_cascade = None
        # Support CascadeClassifier if available in OpenCV build
        if hasattr(cv2, "CascadeClassifier") and hasattr(cv2, "data") and hasattr(cv2.data, "haarcascades"):
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            try:
                self.face_cascade = cv2.CascadeClassifier(cascade_path)
            except Exception:
                self.face_cascade = None

    def decode_image_base64(self, b64_string: str) -> Optional[np.ndarray]:
        """Decodes a base64 encoded data URI or raw string to OpenCV BGR image."""
        try:
            if "," in b64_string:
                b64_string = b64_string.split(",")[1]
            img_data = base64.b64decode(b64_string, validate=True)
            if len(img_data) > 5 * 1024 * 1024:
                return None
            nparr = np.frombuffer(img_data, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            return img
        except Exception as e:
            print(f"[ERROR] Decoding base64 image failed: {e}")
            return None

    def detect_faces(self, image: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """
        Detects faces in image. Returns list of bounding boxes (x, y, w, h).
        Falls back to central focal region if cascade is not present.
        """
        h, w = image.shape[:2]
        if self.face_cascade and not self.face_cascade.empty():
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            gray = cv2.equalizeHist(gray)
            faces = self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=4,
                minSize=(40, 40)
            )
            if len(faces) > 0:
                return [(int(x), int(y), int(w), int(h)) for (x, y, w, h) in faces]

        return []

    def extract_face_embedding(self, image: np.ndarray, bbox: Optional[Tuple[int, int, int, int]] = None) -> Optional[np.ndarray]:
        """
        Extracts a normalized 128-dimensional facial feature vector from face crop.
        Uses normalized multi-scale luminance and gradient histogram features.
        """
        try:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            if bbox:
                x, y, w, h = bbox
                face_roi = gray[y:y+h, x:x+w]
            else:
                faces = self.detect_faces(image)
                if not faces:
                    return None
                x, y, w, h = faces[0]
                face_roi = gray[y:y+h, x:x+w]

            # Normalize to 64x64
            face_resized = cv2.resize(face_roi, (64, 64))
            face_eq = cv2.equalizeHist(face_resized)

            # Compute normalized spatial blocks (8x8 grid -> 64 values) + 64 intensity quantiles
            blocks = []
            for r in range(0, 64, 8):
                for c in range(0, 64, 8):
                    block = face_eq[r:r+8, c:c+8]
                    blocks.append(float(np.mean(block)))

            hist = cv2.calcHist([face_eq], [0], None, [64], [0, 256]).flatten()
            embedding = np.concatenate([np.array(blocks, dtype=float), hist.astype(float)])
            norm = np.linalg.norm(embedding)
            if norm > 0:
                embedding = embedding / norm
            return embedding
        except Exception as e:
            print(f"[ERROR] Extracting face embedding failed: {e}")
            return None

    def embedding_to_string(self, embedding: np.ndarray) -> str:
        """Converts numpy array embedding to comma-separated string for DB storage."""
        return ",".join(f"{x:.6f}" for x in embedding.tolist())

    def string_to_embedding(self, s: str) -> Optional[np.ndarray]:
        """Parses stored embedding string back to numpy vector."""
        try:
            vals = [float(x) for x in s.split(",") if x.strip()]
            return np.array(vals, dtype=float)
        except Exception:
            return None

    def match_face(self, query_embedding: np.ndarray, known_embeddings: Dict[str, np.ndarray], threshold: float = 0.70) -> Optional[Dict[str, Any]]:
        """
        Compares query embedding with known student embeddings using Cosine Similarity.
        Returns matched student_id, confidence, or None.
        """
        best_id = None
        best_sim = -1.0

        for s_id, target_emb in known_embeddings.items():
            if target_emb is None or len(target_emb) != len(query_embedding):
                continue
            dot = np.dot(query_embedding, target_emb)
            sim = dot / (np.linalg.norm(query_embedding) * np.linalg.norm(target_emb) + 1e-9)
            if sim > best_sim:
                best_sim = sim
                best_id = s_id

        if best_sim >= threshold and best_id is not None:
            return {
                "matched": True,
                "student_id": best_id,
                "confidence": round(float(best_sim) * 100, 1)
            }
        return {
            "matched": False,
            "best_student_id": best_id,
            "confidence": round(float(max(best_sim, 0.0)) * 100, 1),
            "threshold": threshold * 100
        }


# Singleton instance
face_engine = FaceRecognitionEngine()
