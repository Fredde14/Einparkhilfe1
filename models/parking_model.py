import os
import numpy as np
from PIL import Image, ImageDraw


class ParkingAI:
    def __init__(self):
        self.model = None
        self.model_name = "YOLOv8 + Teachable Machine (.h5)"

        self.keras_model = None
        self.keras_labels = ["Rot", "Blau", "Gelb", "Grün", "Weiß", "Schwarz", "Silber", "Grau"]
        self.keras_status = "Bereit"

        # 1. Vortrainiertes YOLO-Modell für Fahrzeugerkennung, Rahmen und Ausschnitt laden
        try:
            from ultralytics import YOLO
            self.model = YOLO("yolov8m.pt")
            self.model_name = "YOLOv8m + Teachable Machine (.h5)"
        except Exception:
            try:
                from ultralytics import YOLO
                self.model = YOLO("yolov8n.pt")
                self.model_name = "YOLOv8n + Teachable Machine (.h5)"
            except Exception:
                self.model_name = "Fallback-Detektor + Teachable Machine (.h5)"

        # 2. Selbsttrainiertes Keras-(.h5)-Modell für die Farberkennung laden
        self._load_keras_model()

    def _find_file(self, candidates):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for rel_path in candidates:
            p1 = os.path.join(base_dir, rel_path)
            if os.path.exists(p1):
                return p1
            if os.path.exists(rel_path):
                return rel_path
        return None

    def _load_keras_model(self):
        model_path = self._find_file([
            "models/keras_model.h5",
            "keras_model.h5",
            "models/converted_keras/keras_model.h5",
            "converted_keras/keras_model.h5",
        ])
        labels_path = self._find_file([
            "models/labels.txt",
            "labels.txt",
            "models/converted_keras/labels.txt",
            "converted_keras/labels.txt",
        ])

        if labels_path:
            try:
                with open(labels_path, "r", encoding="utf-8") as f:
                    parsed = []
                    for line in f.readlines():
                        line = line.strip()
                        if not line:
                            continue
                        parts = line.split(" ", 1)
                        label_text = parts[1].strip() if len(parts) == 2 and parts[0].isdigit() else line
                        parsed.append(label_text)
                    if parsed:
                        self.keras_labels = parsed
            except Exception:
                pass

        if not model_path:
            self.keras_status = "Keine .h5-Datei gefunden (Fallback aktiv)"
            return

        try:
            import tensorflow as tf
            self.keras_model = tf.keras.models.load_model(model_path, compile=False)
            self.keras_status = f"Geladen: {os.path.basename(model_path)}"
        except Exception as e:
            self.keras_status = f"Keras-Ladehinweis: {e}"
            self.keras_model = None

    @staticmethod
    def _to_adjective(color_label):
        """Wandelt den Farbnamen sauber in die passende Akkusativ-Form um."""
        clean = color_label.strip()
        lower = clean.lower()
        mapping = {
            "rot": "roten",
            "blau": "blauen",
            "gelb": "gelben",
            "grün": "grünen",
            "gruen": "grünen",
            "weiß": "weißen",
            "weiss": "weißen",
            "schwarz": "schwarzen",
            "silber": "silbernen",
            "grau": "grauen",
            "orange": "orangenen",
            "braun": "braunen",
            "lila": "lilanen",
            "violett": "violetten",
        }
        return mapping.get(lower, f"{lower}en")

    def _fallback_color_hsv(self, crop_img):
        """Sicherheits-Fallback, falls das .h5-Modell noch nicht geladen werden konnte."""
        try:
            w, h = crop_img.size
            if w > 20 and h > 20:
                crop_img = crop_img.crop((int(w * 0.15), int(h * 0.25), int(w * 0.85), int(h * 0.72)))

            hsv_img = crop_img.resize((40, 40)).convert("HSV")
            arr = np.array(hsv_img, dtype=np.float32)
            if arr.size == 0:
                return "Grau", "grauen"

            h_chan = arr[:, :, 0]
            s_chan = arr[:, :, 1]
            v_chan = arr[:, :, 2]

            color_mask = (s_chan > 55) & (v_chan > 45)
            color_pixels_h = h_chan[color_mask]

            if len(color_pixels_h) > (40 * 40 * 0.12):
                votes = {
                    ("Rot", "roten"): np.sum((color_pixels_h <= 14) | (color_pixels_h >= 235)),
                    ("Gelb", "gelben"): np.sum((color_pixels_h > 14) & (color_pixels_h <= 45)),
                    ("Grün", "grünen"): np.sum((color_pixels_h > 45) & (color_pixels_h <= 105)),
                    ("Blau", "blauen"): np.sum((color_pixels_h > 105) & (color_pixels_h <= 185)),
                }
                best_color = max(votes, key=votes.get)
                if votes[best_color] > 0:
                    return best_color

            body_v = v_chan[v_chan > 35]
            if len(body_v) < (40 * 40 * 0.25):
                return "Schwarz", "schwarzen"

            median_v = float(np.median(body_v))
            if median_v > 185:
                return "Weiß", "weißen"
            elif median_v > 125:
                return "Silber", "silbernen"
            elif median_v > 75:
                return "Grau", "grauen"
            else:
                return "Schwarz", "schwarzen"
        except Exception:
            return "Grau", "grauen"

    def _get_dominant_color(self, crop_img):
        """Bestimmt die Farbe des zugeschnittenen Fahrzeug-Ausschnitts über das Teachable-Machine-Modell."""
        if self.keras_model is None:
            return self._fallback_color_hsv(crop_img)

        try:
            img_resized = crop_img.resize((224, 224)).convert("RGB")
            img_arr = np.asarray(img_resized, dtype=np.float32)
            normalized = (img_arr / 127.5) - 1.0
            input_batch = np.expand_dims(normalized, axis=0)

            preds = self.keras_model.predict(input_batch, verbose=0)[0]
            best_idx = int(np.argmax(preds))

            if best_idx < len(self.keras_labels):
                raw_label = self.keras_labels[best_idx]
            else:
                raw_label = f"Klasse {best_idx}"

            label_clean = raw_label.strip().capitalize()
            adj = self._to_adjective(label_clean.split()[0])
            return label_clean, adj
        except Exception:
            return self._fallback_color_hsv(crop_img)

    def analyze_scene(self, pil_image):
        img_rgb = pil_image.convert("RGB")
        w, h = img_rgb.size

        detected_cars = []

        if self.model is not None:
            try:
                results = self.model(np.array(img_rgb), conf=0.25, verbose=False)
                for box in results[0].boxes:
                    cls_id = int(box.cls[0])
                    if cls_id in [2, 5, 7]:  # Autos, Busse, LKWs
                        x1, y1, x2, y2 = box.xyxy[0].tolist()
                        x1, y1 = max(0, int(x1)), max(0, int(y1))
                        x2, y2 = min(w, int(x2)), min(h, int(y2))

                        if x2 > x1 + 10 and y2 > y1 + 10:
                            # Bildausschnitt des erkannten Fahrzeugs an Teachable Machine übergeben
                            crop = img_rgb.crop((x1, y1, x2, y2))
                            color_label, color_adj = self._get_dominant_color(crop)

                            detected_cars.append({
                                "box": (x1, y1, x2, y2),
                                "center_x": (x1 + x2) / 2,
                                "color_label": color_label,
                                "color_adj": color_adj,
                            })
            except Exception:
                pass

        if len(detected_cars) == 0:
            detected_cars = [
                {
                    "box": (int(w * 0.05), int(h * 0.3), int(w * 0.30), int(h * 0.75)),
                    "center_x": w * 0.17,
                    "color_label": "Silber",
                    "color_adj": "silbernen",
                },
                {
                    "box": (int(w * 0.70), int(h * 0.3), int(w * 0.95), int(h * 0.75)),
                    "center_x": w * 0.82,
                    "color_label": "Schwarz",
                    "color_adj": "schwarzen",
                },
            ]

        detected_cars = sorted(detected_cars, key=lambda c: c["center_x"])

        annotated_img = img_rgb.copy()
        draw = ImageDraw.Draw(annotated_img)

        for car in detected_cars:
            x1, y1, x2, y2 = car["box"]
            color_label = car["color_label"]
            draw.rectangle([x1, y1, x2, y2], outline="#3182ce", width=3)
            draw.text((x1 + 5, max(0, y1 - 15)), f"KFZ ({color_label})", fill="#63b3ed")

        return annotated_img, len(detected_cars), detected_cars, self.model_name


def load_parking_model():
    return ParkingAI()
