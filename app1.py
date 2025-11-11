from flask import Flask, jsonify, render_template
from paho.mqtt import client as mqtt_client
import mysql.connector, json
import random
from datetime import datetime



app = Flask(__name__)

# ===========================================
# 🧱 KONEKSI DATABASE
# ===========================================
def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",           # ganti kalau MySQL kamu pakai password
        database="sensor_db"   # sesuaikan nama DB kamu
    )

# ===========================================
# 💾 SIMPAN DATA KE DATABASE
# ===========================================
def save_to_db(suhu, humidity, lux):
    try:
        db = get_connection()
        cursor = db.cursor()
        query = "INSERT INTO data_sensor (suhu, humidity, lux) VALUES (%s, %s, %s)"
        values = (suhu, humidity, lux)
        cursor.execute(query, values)
        db.commit()
        print("✅ Data tersimpan:", suhu, humidity, lux)
    except mysql.connector.Error as err:
        print("⚠️ MySQL Error:", err)
    finally:
        try:
            cursor.close()
            db.close()
        except:
            pass



# ===========================================
# 📩 CALLBACK KALAU ADA PESAN MASUK DARI MQTT
# ===========================================
def on_message(client, userdata, msg):
    print(f"\n📩 Pesan diterima dari topik: {msg.topic}")
    try:
        data = json.loads(msg.payload.decode())
        print("📦 Data diterima:", data)
        save_to_db(data["suhu"], data["humidity"], data.get("lux", 0))
        print("💾 Tersimpan ke DB.\n")
    except Exception as e:
        print("⚠️ Gagal parsing/simpan data:", e)


# ===========================================
# ⚙️ SETUP MQTT CLIENT
# ===========================================
broker = 'broker.hivemq.com'   # broker kamu
port = 1883                    # port MQTT default
topic = 'iot/sensor'           # topik tempat ESP32 publish
client_id = f'FlaskServer_{random.randint(1000,9999)}'    # ID unik untuk server Flask kamu

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print("✅ Flask terhubung ke broker HiveMQ")
        client.subscribe(topic)
        print(f"📡 Flask subscribe ke topik: {topic}")
    else:
        print("❌ Gagal konek ke broker, kode:", rc)

# Inisialisasi client
mqtt_client_obj = mqtt_client.Client(client_id=client_id, protocol=mqtt_client.MQTTv311)

# Callback saat connect dan saat terima pesan
mqtt_client_obj.on_connect = on_connect
mqtt_client_obj.on_message = on_message

# Reconnect delay otomatis biar stabil
mqtt_client_obj.reconnect_delay_set(min_delay=1, max_delay=10)

# Connect ke broker
mqtt_client_obj.connect(broker, port)
mqtt_client_obj.loop_start()  # biar Flask & MQTT jalan bareng

# ===========================================
# 🌐 ROUTE FLASK UNTUK CEK DATA
# ===========================================
@app.route('/')
def index():
    return render_template('index1.html')

from datetime import datetime

@app.route('/data')
def get_data():
    db = get_connection()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM data_sensor ORDER BY id DESC")
    data = cursor.fetchall()
    cursor.close()
    db.close()

    # kalau timestamp = None (NULL), ganti jadi waktu sekarang
    for row in data:
        if row.get("timestamp") is None:
            row["timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    print("Data dikirim ke web:", data)
    return jsonify(data)

@app.route('/control/<command>', methods=['GET'])
def control_sensor(command):
    mqtt_client_obj.publish("iot/control", command)
    return jsonify({"status": "ok", "command": command})




# ===========================================
# 🚀 JALANKAN FLASK SERVER
# ===========================================
if __name__ == '__main__':
    print("🚀 Menghubungkan Flask ke broker HiveMQ...")
    app.run(host='0.0.0.0', port=5000, debug=True)
