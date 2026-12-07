# 🅿️ KI Parkassistent (Smart Parking Guide)

Ein interaktiver **Streamlit-Parkassistent** für das Einparken zwischen zwei erkannten Fahrzeugen. Die App kombiniert Objekterkennung mit **YOLOv8**, eine eigene **Farbklassifikation** (Teachable Machine `.h5` mit **HSV-Fallback**) sowie eine Puffer-Berechnung und schrittweise Cockpit-Anweisungen.

---

## ✨ Was die App macht

1. **Fahrzeug- & Park-Einstellungen (`Home`)**
   - Festlegen von **Autolänge**, **Autobreite** und **Park-Typ** (*Längseinparken (Parallel)* oder *Querseinparken (Senkrecht)*).
   - Die Einstellungen bleiben während der gesamten Sitzung erhalten.

2. **Foto-Upload & Lückenprüfung (`Funktionsbildschirm`)**
   - Upload eines Fotos der Parksituation (empfohlen aus ca. **5 m Entfernung**).
   - Angabe der Parklückenlänge und Berechnung von Mindestbedarf und **Rangier-Puffer** (`Dein Auto`, `Parklücke`, `Rangier-Puffer`).
   - Status- und Fehlerhinweise, falls keine Fahrzeuge erkannt werden oder ein Modell ausweicht.

3. **KI-Szenen- & Farbanalyse**
   - **YOLOv8** erkennt Fahrzeuge im Bild und nummeriert sie von links nach rechts (`#1`, `#2`, ...).
   - Für erkannte Fahrzeuge wird die Farbe bestimmt – über das **Teachable-Machine-Modell (`keras_model.h5` + `labels.txt`)** oder automatisch über den **HSV-Fallback**, falls das Keras-Modell nicht geladen oder aufgerufen werden kann.

4. **Auswahl der Begrenzungsfahrzeuge & Cockpit-Guide**
   - Auswahl der beiden konkreten Fahrzeuge (z. B. `Auto #2` und `Auto #3`), zwischen denen eingeparkt werden soll; diese werden im Bild **grün** hervorgehoben.
   - Schrittweise Manöver-Steuerung (`Schritt 1` bis `Schritt 4`) mit farbbasierten Anweisungen, die sich automatisch an den gewählten Fahrzeugen und dem Park-Typ orientieren.

---

## 🧠 Architektur & Aufbau

```text
├── app.py                  # Streamlit-UI, Navigation, Puffer-Logik & Cockpit-Guide
├── models/
│   ├── parking_model.py      # YOLOv8-Erkennung, Keras-Farbmodell & HSV-Fallback
│   ├── keras_model.h5      # Optionales Teachable-Machine-Modell (Farben)
│   └── labels.txt          # Klassenbezeichnungen für das Keras-Modell
├── packages.txt            # Systempakete für Streamlit Cloud (z. B. libgl1)
└── requirements.txt        # Python-Abhängigkeiten
