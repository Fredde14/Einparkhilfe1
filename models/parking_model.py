import os
import numpy as np
from PIL import Image, ImageDraw


class ParkingAI:
    def __init__(self):
        self.model = None
        self.yolo_status = "Nicht geladen"

        self.keras_model = None
        self.keras_labels = ["Rot", "Blau", "Gelb", "Grün", "Weiß", "Schwarz", "Silber", "Grau"]
        self.keras_status = "Nicht geladen"
        self.last_color_source = "Noch keine Analyse"

        self._load_yolo_model()
        self._load_keras_model()
        self.model_name = f"{self.yolo_status} | {self.keras_status}"

    def _find_file(self, candidates):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for rel_path in candidates:
            p1 = os.path.join(base_dir, rel_path)
            if os.path.exists(p1):
                return p1
            if os.path.exists(rel_path):
                return rel_path
        return None

    def _load_yolo_model(self):
        try:
            from ultralytics import YOLO
            for weights in ["yolov8n.pt", "yolov8m.pt"]:
                try:
                    self.model = YOLO(weights)
                    self.yolo_status = f"{weights} aktiv"
                    return
                except Exception:
                    continue
            self.yolo_status = "YOLO-Gewichte konnten nicht geladen werden"
        except Exception as e:
            self.yolo_status = f"YOLO-Importfehler: {e}"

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
            except Exception as e:
                self.keras_status = f"Labels-Fehler: {e}"

        if not model_path:
            self.keras_status = "keras_model.h5 nicht gefunden (HSV-Fallback)"
            return

        try:
            import tensorflow as tf

            class FixedDepthwiseConv2D(tf.keras.layers.DepthwiseConv2D):
                def __init__(self, **kwargs):
                    kwargs.pop("groups", None)
                    super().__init__(**kwargs)

            try:
                self.keras_model = tf.keras.models.load_model(model_path, compile=False)
            except Exception:
                self.keras_model = tf.keras.models.load_model(
                    model_path,
                    compile=False,
                    custom_objects={"DepthwiseConv2D": FixedDepthwiseConv2D},
                )

            self.keras_status = f"Keras .h5 aktiv ({len(self.keras_labels)} Klassen)"
        except Exception as e:
            self.keras_status = f"Keras-Fehler: {e} (HSV-Fallback)"
            self.keras_model = None

    @staticmethod
    def _to_adjective(color_label):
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
        self.last_color_source = "HSV-Fallback"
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

    def _predict_keras_safe(self, input_batch):
        import tensorflow as tf

        tensor_input = tf.convert_to_tensor(input_batch, dtype=tf.float32)
        try:
            out = self.keras_model(tensor_input, training=False)
            if isinstance(out, dict):
                out = next(iter(out.values()))
            return np.asarray(out)[0]
        except Exception:
            if hasattr(self.keras_model, "layers") and len(self.keras_model.layers) >= 2:
                x = tensor_input
                for layer in self.keras_model.layers[:-1]:
                    x = layer(x, training=False)
                last_layer = self.keras_model.layers[-1]
                if hasattr(last_layer, "input_names") and last_layer.input_names:
                    out = last_layer({last_layer.input_names[0]: x}, training=False)
                else:
                    out = last_layer(x, training=False)
                if isinstance(out, dict):
                    out = next(iter(out.values()))
                return np.asarray(out)[0]
            raise

    def _get_dominant_color(self, crop_img):
        if self.keras_model is None:
            return self._fallback_color_hsv(crop_img)

        try:
            img_resized = crop_img.resize((224, 224)).convert("RGB")
            img_arr = np.asarray(img_resized, dtype=np.float32)
            normalized = (img_arr / 127.5) - 1.0
            input_batch = np.expand_dims(normalized, axis=0)

            preds = self._predict_keras_safe(input_batch)
            best_idx = int(np.argmax(preds))
            confidence = float(preds[best_idx]) * 100.0

            if best_idx < len(self.keras_labels):
                raw_label = self.keras_labels[best_idx]
            else:
                raw_label = f"Klasse {best_idx}"

            label_clean = raw_label.strip().capitalize()
            adj = self._to_adjective(label_clean.split()[0])
            self.last_color_source = f"Teachable Machine ({confidence:.0f}%)"
            return label_clean, adj
        except Exception as e:
            self.keras_status = f"Predict-Fehler: {e}"
            return self._fallback_color_hsv(crop_img)

    def analyze_scene(self, pil_image, selected_indices=None):
        """
        Analysiert die Szene, nummeriert Fahrzeuge von links nach rechts (#1, #2, ...)
        und hebt optional die beiden ausgewählten Begrenzungsfahrzeuge hervor.
        selected_indices: Tuple/Liste aus zwei 0-basierten Indizes, z. B. (1, 2) für Auto #2 und #3.
        """
        img_rgb = pil_image.convert("RGB")
        w, h = img_rgb.size

        detected_cars = []

        if self.model is not None:
            try:
                results = self.model(np.array(img_rgb), imgsz=1280, conf=0.15, verbose=False)
                for box in results[0].boxes:
                    cls_id = int(box.cls[0])
                    if cls_id in [2, 3, 5, 7]:
                        x1, y1, x2, y2 = box.xyxy[0].tolist()
                        x1, y1 = max(0, int(x1)), max(0, int(y1))
                        x2, y2 = min(w, int(x2)), min(h, int(y2))

                        if x2 > x1 + 15 and y2 > y1 + 15:
                            crop = img_rgb.crop((x1, y1, x2, y2))
                            color_label, color_adj = self._get_dominant_color(crop)

                            detected_cars.append({
                                "box": (x1, y1, x2, y2),
                                "center_x": (x1 + x2) / 2,
                                "color_label": color_label,
                                "color_adj": color_adj,
                            })
            except Exception as e:
                self.yolo_status = f"Scan-Fehler: {e}"

        detected_cars = sorted(detected_cars, key=lambda c: c["center_x"])
        for idx, car in enumerate(detected_cars, start=1):
            car["num"] = idx

        selected_set = set(selected_indices) if selected_indices is not None else set()

        annotated_img = img_rgb.copy()
        draw = ImageDraw.Draw(annotated_img)

        for idx, car in enumerate(detected_cars):
            x1, y1, x2, y2 = car["box"]
            num = car["num"]
            color_label = car["color_label"]
            is_selected = idx in selected_set

            box_color = "#22c55e" if is_selected else "#3182ce"
            text_color = "#4ade80" if is_selected else "#63b3ed"
            box_width = 5 if is_selected else 3
            prefix = "ZIEL " if is_selected else ""

            draw.rectangle([x1, y1, x2, y2], outline=box_color, width=box_width)
            draw.text((x1 + 6, max(0, y1 - 18)), f"{prefix}#{num} KFZ ({color_label})", fill=text_color)

        status_info = f"{self.yolo_status} | {self.keras_status} | Quelle: {self.last_color_source}"
        return annotated_img, len(detected_cars), detected_cars, status_info


def load_parking_model():
    return ParkingAI()
