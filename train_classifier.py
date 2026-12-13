import cv2
import numpy as np
import os
from sklearn.svm import SVC
from sklearn.model_selection import train_test_split
from skimage.feature import hog
import joblib

class HogSvmClassifier:
    def __init__(self):
        self.model = SVC(kernel='linear', probability=True)

    def extract_features(self, image_path, size=(64, 64)):
        # Load as grayscale
        img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
        if img is None: return None

        # Resize to a fixed size
        img = cv2.resize(img, size)

        # Extract HOG features (captures line directions)
        features = hog(img, orientations=9, pixels_per_cell=(8, 8),
                       cells_per_block=(2, 2), block_norm='L2-Hys', visualize=False)
        return features

    def train(self, image_paths, labels):
        print("Extracting features...")
        X, y = [], []
        for path, label in zip(image_paths, labels):
            feat = self.extract_features(path)
            if feat is not None:
                X.append(feat)
                y.append(label)

        print("Training SVM...")
        self.model.fit(X, y)
        print("Training complete!")

    def predict(self, image_path):
        feat = self.extract_features(image_path)
        if feat is None: return {"useful": False, "confidence": 0.0}

        pred = self.model.predict([feat])[0]
        conf = np.max(self.model.predict_proba([feat]))

        return {"useful": bool(pred), "confidence": float(conf)}

    def save(self, path):
        joblib.dump(self.model, path)

    def load(self, path):
        self.model = joblib.load(path)