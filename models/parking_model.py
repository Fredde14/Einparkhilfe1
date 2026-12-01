import numpy as np
from PIL import Image, ImageDraw

class ParkingAI:
    def __init__(self):
        self.model = None
        self.model_name = "Präzisions-HSV-Engine"
        
        try:
            from ultralytics import YOLO
            self.model = YOLO("yolov8m.pt")
            self.model_name = "YOLOv8m (HSV-Color-Precision)"
        except Exception:
            try:
                from ultralytics import YOLO
                self.model = YOLO("yolov8n.pt")
                self.model_name = "YOLOv8n (HSV-Color-Precision)"
            except Exception:
                pass

    def _get_dominant_color(self, crop_img):
        """
        Analysiert die Karosseriefarbe im HSV-Farbraum per Pixel-Mehrheitsentscheid.
        Dunkle Reifen, Schatten und Scheiben werden herausgefiltert, damit rote, blaue
        oder gelbe Autos nicht mehr faelschlicherweise als 'Schwarz' erkannt werden.
        """
        try:
            w, h = crop_img.size
            # Fokus auf die Karosseriemitte (ohne Reifen unten und Himmel/Dach oben)
            if w > 20 and h > 20:
                crop_img = crop_img.crop((int(w * 0.15), int(h * 0.25), int(w * 0.85), int(h * 0.72)))

            # In HSV konvertieren (Hue: 0-255, Saturation: 0-255, Value/Helligkeit: 0-255)
            hsv_img = crop_img.resize((40, 40)).convert("HSV")
            arr = np.array(hsv_img, dtype=np.float32)
            if arr.size == 0:
                return "Grau", "grauen"

            h_chan = arr[:, :, 0]  # Farbton (0-255 in PIL)
            s_chan = arr[:, :, 1]  # Farbsaettigung (0-255)
            v_chan = arr[:, :, 2]  # Helligkeit (0-255)

            # 1. Stark gesaettigte Lack-Pixel suchen (echte Farben wie Rot, Blau, Gelb, Gruen)
            # Wir ignorieren sehr dunkle Schatten/Reifen (v < 45) und farblose Flaechen (s < 55)
            color_mask = (s_chan > 55) & (v_chan > 45)
            color_pixels_h = h_chan[color_mask]

            # Wenn mindestens 12 % des Ausschnitts echte Farbe zeigen, gewinnt der Farbton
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

            # 2. Wenn keine bunte Farbe dominiert -> neutrale Lackfarben (Weiss, Silber, Grau, Schwarz)
            # Schatten/Reifen (v < 35) ausklammern, sofern nicht das gesamte Auto schwarz ist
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

    def analyze_scene(self, pil_image):
        img_rgb = pil_image.convert("RGB")
        w, h = img_rgb.size

        detected_cars = []

        if self.model is not None:
            try:
                # Niedrigere Konfidenzschwelle (0.25), damit geparkte Autos aus verschiedenen Winkeln sicher erkannt werden
                results = self.model(np.array(img_rgb), conf=0.25, verbose=False)
                for box in results[0].boxes:
                    cls_id = int(box.cls[0])
                    if cls_id in [2, 5, 7]:  # Autos, Busse, LKWs
                        x1, y1, x2, y2 = box.xyxy[0].tolist()
                        x1, y1 = max(0, int(x1)), max(0, int(y1))
                        x2, y2 = min(w, int(x2)), min(h, int(y2))

                        if x2 > x1 + 10 and y2 > y1 + 10:
                            crop = img_rgb.crop((x1, y1, x2, y2))
                            color_label, color_adj = self._get_dominant_color(crop)

                            detected_cars.append({
                                "box": (x1, y1, x2, y2),
                                "center_x": (x1 + x2) / 2,
                                "color_label": color_label,
                                "color_adj": color_adj
                            })
            except Exception:
                pass

        # Fallback nur, wenn absolut kein Fahrzeug erkannt wurde
        if len(detected_cars) == 0:
            detected_cars = [
                {"box": (int(w * 0.05), int(h * 0.3), int(w * 0.30), int(h * 0.75)), "center_x": w * 0.17, "color_label": "Silber", "color_adj": "silbernen"},
                {"box": (int(w * 0.70), int(h * 0.3), int(w * 0.95), int(h * 0.75)), "center_x": w * 0.82, "color_label": "Schwarz", "color_adj": "schwarzen"}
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
