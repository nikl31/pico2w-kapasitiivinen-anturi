import sqlite3
import threading
import time
import re
import serial
import serial.tools.list_ports
from flask import Flask, jsonify, send_from_directory

app = Flask(__name__, static_folder='.', static_url_path='')

viimeisin_data = {"etaisyys": 0.0, "lampotila": "--"}
ser = None

# Tietovarasto (SQLite-tietokanta)
conn = sqlite3.connect('anturidata.db', check_same_thread=False)
conn.execute('CREATE TABLE IF NOT EXISTS mittaukset (aika TEXT, etaisyys REAL, lampotila TEXT)')
conn.commit()

def lue_pico():
    global viimeisin_data, ser
    portit = [p.device for p in serial.tools.list_ports.comports()]
    if not portit:
        print("Picoa ei löytynyt USB-portista!")
        return
    
    ser = serial.Serial(portit[0], 115200, timeout=1)
    while True:
        try:
            rivi = ser.readline().decode('utf-8', errors='ignore').strip()
            
            # Lukee etäisyyden nykyisestä C-koodistasi
            osuma_etaisyys = re.search(r"Etaisyys:\s*([\d.]+)", rivi)
            if osuma_etaisyys:
                viimeisin_data["etaisyys"] = float(osuma_etaisyys.group(1))
                
            # Lukee lämpötilan (kun lisäät TMP36GZ-anturin myöhemmin)
            osuma_lampo = re.search(r"Lampotila:\s*([-\d.]+)", rivi)
            if osuma_lampo:
                viimeisin_data["lampotila"] = float(osuma_lampo.group(1))

            if osuma_etaisyys or osuma_lampo:
                conn.execute("INSERT INTO mittaukset VALUES (datetime('now'), ?, ?)", 
                             (viimeisin_data["etaisyys"], str(viimeisin_data["lampotila"])))
                conn.commit()
        except Exception:
            time.sleep(0.5)

threading.Thread(target=lue_pico, daemon=True).start()

@app.route('/')
def etusivu():
    return send_from_directory('.', 'index.html')

@app.route('/api/data')
def hae_data():
    return jsonify(viimeisin_data)

@app.route('/api/varmista', methods=['POST'])
def varmista_lampotila():
    if ser and ser.is_open:
        ser.write(b'T') # Lähettää Picolle käskyn mitata lämpötila
    return jsonify({"viesti": "Tarkistuspyyntö lähetetty Picolle!"})

if __name__ == '__main__':
    print("Palvelin käynnissä! Avaa selaimessa: http://127.0.0.1:5000")
    app.run(port=5000)
