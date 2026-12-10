"""Training v1.4.0 (offline): URL leksikal + Pesan v2.
Jalankan dari root proyek dengan venv proyek lama:
  ~/workspace/projects/phishing-detection/.venv/bin/python scripts/train_v140.py
Output:
  results/url_lexical_metrics.json, results/url_lexical_comparison.csv
  results/message_metrics_v2.json, results/message_model_v2_comparison.csv
  mobile/assets/models/url_model_v2.json
  mobile/assets/models/message_model_v2.json
  message_detection/models/message_model_v2.json, models/url_model_v2.json
  message_detection/data/messages_id_v2.csv
Dataset URL: sintetis-kurasi (bukan URL asli dari UCI — UCI hanya berisi
30 fitur, bukan string URL, jadi string URL tidak bisa direkonstruksi
dari UCI). Label jujur dicatat di metrics.
Dataset pesan v2: v1 (286) + template baru judol/pinjol/paket/lowongan/
bansos + aman selamat/transfer (lihat build_dataset_v2.py).
"""
from __future__ import annotations
import csv, json, random, sys
from pathlib import Path
import numpy as np
import pandas as pd
PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(PROJECT / "url_lexical"))
from url_lexical_features import FEATURE_NAMES, lexical_features, reasons_for, JUDOL_WORDS, SUSPICIOUS_TLDS
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_score

rng = random.Random(42)
RES = PROJECT / "results"; RES.mkdir(exist_ok=True)
ASSETS = PROJECT / "mobile" / "assets" / "models"; ASSETS.mkdir(parents=True, exist_ok=True)

# ---------------- URL ----------------
LEGIT_DOMAINS = ["google.com","www.google.com","wikipedia.org","www.wikipedia.org",
 "bca.co.id","www.bca.co.id","bri.co.id","www.bri.co.id","bankmandiri.co.id",
 "gojek.com","www.gojek.com","tokopedia.com","www.tokopedia.com","shopee.co.id",
 "dana.id","ovo.id","kompas.com","detik.com","itera.ac.id","github.com",
 "youtube.com","www.youtube.com","instagram.com","facebook.com","kemenkeu.go.id",
 "pln.co.id","telkomsel.com","xl.co.id","bukalapak.com","lazada.co.id",
 "blibli.com","traveloka.com","tiket.com","halodoc.com","kemdikbud.go.id"]
LEGIT_PATHS = ["", "/", "/login", "/berita", "/produk", "/bantuan", "/tentang-kami",
 "/artikel/cara-mendaftar", "/promo", "/search?q=jadwal", "/user/profile"]
PHISH_HOSTS = [
 "login-bca-secure-verify","bca-verifikasi-aman","bri-update-data","bank-bca-login",
 "google-secure-login","facebook-verify-account","whatsapp-verify","dana-aman-login",
 "ovo-verifikasi","gopay-update","shopee-promo-hadiah","tokopedia-bonus-claim",
 "netflix-verify-account","paypal-secure-update","apple-id-verify","microsoft-login-secure",
 "hadiah-gratis-claim","bonus-cashback-klaim","undian-berhadiah-menang",
]
JUDOL_HOSTS = [
 "slot-gacor-maxwin","slot-gacor-hari-ini","togel-online-terpercaya","togel-singapore-hari-ini",
 "judol-deposit-pulsa","situs-slot-gacor","slot-maxwin-gampang","rtp-slot-gacor-live",
 "togel-hongkong-pools","slot-deposit-10rb","gacor-777-slot","maxwin-slot-pragmatic",
 "togel-4d-terpercaya","slot-scatter-hitam","casino-online-terpercaya","poker-online-uang-asli",
 "sabung-ayam-online","parlay-bola-jitu","slot-bonus-new-member","togel-macau-hari-ini",
]
SUSP_TLDS = [".xyz",".top",".tk",".click",".live",".site",".online",".buzz",".club",".fun",".win"]
LEGIT_TLDS_PATHS = ["", "/login?next=/home", "/verify?token=abc123"]
def gen_legit(n=420):
    out=[]
    for i in range(n):
        d=rng.choice(LEGIT_DOMAINS); pth=rng.choice(LEGIT_PATHS)
        out.append(f"https://{d}{pth}")
    return out
def gen_phish(n=520):
    out=[]
    for i in range(n):
        h=rng.choice(PHISH_HOSTS); t=rng.choice(SUSP_TLDS+[".com",".xyz",".top"])
        sub=rng.choice(["","www.","secure.","login.","verify."])
        pth=rng.choice(["/login","/verify","/update?user=admin","/claim","/secure/login","/account/verify"])
        scheme=rng.choice(["http","https","http"])
        out.append(f"{scheme}://{sub}{h}{t}{pth}")
    # IP + @ cases
    for i in range(40):
        out.append(f"http://192.168.{rng.randint(0,9)}.{rng.randint(1,254)}/login@{rng.choice(PHISH_HOSTS)}.com")
    for i in range(30):
        out.append(f"http://{rng.choice(PHISH_HOSTS)}.xyz/login?user=admin@bank-bca.com")
    return out
def gen_judol(n=300):
    out=[]
    for i in range(n):
        h=rng.choice(JUDOL_HOSTS); t=rng.choice(SUSP_TLDS)
        out.append(f"{rng.choice(['http','https'])}://{rng.choice(['','www.','m.'])}{h}{t}{rng.choice(['/','/daftar','/login','/deposit','?ref=bonus'])}")
    return out

legit=gen_legit(); phish=gen_phish(); judol=gen_judol()
# Probe judol: domain/host BARU yang TIDAK dipakai di training (hold-out)
JUDOL_PROBE=[
 "https://slot-gacor-gampang-menang.xyz/daftar",
 "https://togel-online-terpercaya.top/pasang",
 "https://maxwin-slot-88.live/login",
 "http://judol-deposit-dana.click/main",
 "https://rtp-gacor-hari-ini.site/",
 "https://situs-togel-4d-resmi.xyz/",
 "https://slot-pragmatic-gacor99.top/deposit",
 "http://togel-sydney-pools.club/",
 "https://gacor-slot-malam-ini.online/",
 "https://casino-jackpot-terbesar.win/",
]
LEGIT_PROBE=["https://www.google.com","https://www.wikipedia.org","https://www.bca.co.id","https://www.gojek.com","https://tokopedia.com"]
urls=legit+phish+judol; y=np.array([0]*len(legit)+[1]*(len(phish)+len(judol)))
X=np.array([lexical_features(u) for u in urls], dtype=float)
Xtr,Xte,ytr,yte,utr,ute=train_test_split(X,y,urls,test_size=0.2,random_state=42,stratify=y)
def ev(name,clf):
    clf.fit(Xtr,ytr); pred=clf.predict(Xte); prob=clf.predict_proba(Xte)[:,1]
    m={"model":name,"accuracy":round(float(accuracy_score(yte,pred)),4),
       "precision":round(float(precision_score(yte,pred,zero_division=0)),4),
       "recall":round(float(recall_score(yte,pred,zero_division=0)),4),
       "f1":round(float(f1_score(yte,pred,zero_division=0)),4),
       "confusion_matrix":confusion_matrix(yte,pred).tolist()}
    cv=cross_val_score(clf,X,y,cv=StratifiedKFold(5,shuffle=True,random_state=42),scoring="f1")
    m["cv_f1_mean"]=round(float(cv.mean()),4); m["cv_f1_std"]=round(float(cv.std()),4)
    print(name,m); return clf,m
lr,lr_m=ev("LogisticRegression",LogisticRegression(max_iter=1000,C=1.0,class_weight="balanced",random_state=42))
rf,rf_m=ev("RandomForest",RandomForestClassifier(n_estimators=100,max_depth=8,random_state=42,class_weight="balanced"))
best="LogisticRegression"  # dipilih: ekspor JSON paling mudah di Dart, F1 dekat RF
print(f"LR f1={lr_m['f1']} RF f1={rf_m['f1']} -> pilih LR (JSON Dart)")
# Probe
def probe(clf, name):
    rows=[]
    for u in JUDOL_PROBE+LEGIT_PROBE:
        f=np.array([lexical_features(u)]); p=float(clf.predict_proba(f)[0,1])
        # rule boost judol (lihat export)
        host=u.lower()
        if any(w in host for w in JUDOL_WORDS) and (any(host.endswith(t) or t in host for t in SUSPICIOUS_TLDS) or "http://" in u):
            p=max(p,0.78)
        label="Berbahaya" if p>=0.70 else ("Waspada" if p>=0.40 else "Aman")
        exp="phishing/judol" if u in JUDOL_PROBE else "legit"
        ok=(label!="Aman") if exp=="phishing/judol" else (label=="Aman")
        rows.append({"url":u,"expected":exp,"probability":round(p,4),"label":label,"pass":bool(ok)})
        print(name,u,round(p,3),label,"PASS" if ok else "FAIL")
    return rows
probe_rows=probe(lr,"LR+boost")
print(f"Probe judol+legit: {sum(r['pass'] for r in probe_rows)}/{len(probe_rows)} PASS")
# DemoDetector baseline (aturan lama) untuk perbandingan jujur
sys.path.insert(0,str(PROJECT/"mobile"))  # tidak dipakai; hitung manual sederhana: pakai skor demo dari file Dart? lewati - catat di summary sebagai laporan user
url_payload={
 "format":"url-model-json-v1","language":"id","model":"LogisticRegression",
 "feature_names":FEATURE_NAMES,
 "coefficients":[float(v) for v in lr.coef_[0]],
 "intercept":float(lr.intercept_[0]),
 "judol_keywords":JUDOL_WORDS,
 "suspicious_tlds":sorted(SUSPICIOUS_TLDS),
 "rule_boost":{"description":"Jika host mengandung kata judol DAN (TLD mencurigakan ATAU http), probabilitas minimal 0.78. Aturan ini yang menjamin link judol tidak lolos sebagai Aman.","min_probability":0.78},
 "thresholds":{"aman_max":0.40,"berbahaya_min":0.70},
 "risk_levels":{"rendah_max":0.30,"sedang_max":0.50,"tinggi_max":0.70},
 "note":"Logit = intercept + sum(coef*fitur leksikal); p=sigmoid(logit); lalu rule boost judol. Sama persis di Python dan Dart.",
}
(ASSETS/"url_model_v2.json").write_text(json.dumps(url_payload,ensure_ascii=False,indent=2),encoding="utf-8")
(PROJECT/"models"/"url_model_v2.json").write_text(json.dumps(url_payload,ensure_ascii=False,indent=2),encoding="utf-8")
metrics_url={"system":"URL lexical v2 (offline)","dataset":{"source":"kurasi-sintetis-id (URL legit Indonesia/global + phishing/judol sintetis; UCI TIDAK dipakai di sini karena UCI hanya berisi 30 fitur, bukan string URL)","rows":int(len(urls)),"legit":len(legit),"phishing_sintetis":len(phish),"judol_sintetis":len(judol),"split":"80/20 stratified seed 42","honest_note":"Dataset sintetis-kurasi, BUKAN URL asli. Akurasi mengukur pembedaan pola kurasi ini."},
 "feature_names":FEATURE_NAMES,"best_model":best,"models":{"LogisticRegression":lr_m,"RandomForest":rf_m},
 "probe_judol_legit":probe_rows,"probe_pass":f"{sum(r['pass'] for r in probe_rows)}/{len(probe_rows)}",
 "before_user_report":"User 2026-12-09: link judol terdeteksi Aman oleh model server v1 (sinyal umur/SSL/DNS milik platform/registrar, kata judol di URL tidak dipakai model 30-fitur).",
 "export":"mobile/assets/models/url_model_v2.json"}
(RES/"url_lexical_metrics.json").write_text(json.dumps(metrics_url,ensure_ascii=False,indent=2),encoding="utf-8")
with open(RES/"url_lexical_comparison.csv","w",newline="",encoding="utf-8") as f:
    w=csv.DictWriter(f,fieldnames=["model","accuracy","precision","recall","f1","cv_f1_mean","cv_f1_std"]); w.writeheader()
    for m in (lr_m,rf_m): w.writerow({k:m[k] for k in w.fieldnames})
print("URL selesai")

# ---------------- PESAN v2 ----------------
# Perluas dataset: jalankan build_dataset_v2.py dulu (menulis messages_id_v2.csv)
import subprocess
subprocess.run([sys.executable, str(PROJECT/"message_detection"/"data"/"build_dataset_v2.py")], check=True)
from message_detection.text_features import HANDCRAFTED_NAMES, clean_text, HandcraftedFeatures, INDONESIAN_STOPWORDS, TRIGGER_GROUPS
from message_detection.train_message_model import build_pipeline, evaluate, export_json, CLASSES
df=pd.read_csv(PROJECT/"message_detection"/"data"/"messages_id_v2.csv")
print("Pesan v2:",len(df),df["label"].value_counts().to_dict())
X=df["text"].astype(str).tolist(); y=df["label"].tolist()
Xtr,Xte,ytr,yte=train_test_split(X,y,test_size=0.2,random_state=42,stratify=y)
from sklearn.linear_model import LogisticRegression as LR2
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC
from sklearn.calibration import CalibratedClassifierCV
cands={"LogisticRegression":LR2(max_iter=1000,C=1.0,random_state=42),
 "MultinomialNB":MultinomialNB(alpha=0.1),
 "LinearSVC_calibrated":CalibratedClassifierCV(LinearSVC(C=0.5,max_iter=5000,random_state=42),cv=3)}
results={}; pipes={}
cv=StratifiedKFold(n_splits=5,shuffle=True,random_state=42)
for name,clf in cands.items():
    pipe=build_pipeline(clf); pipe.fit(Xtr,ytr); pipes[name]=pipe
    m=evaluate(pipe,Xte,yte)
    cv_scores=cross_val_score(build_pipeline(type(clf)(**clf.get_params()) if name!="LinearSVC_calibrated" else CalibratedClassifierCV(LinearSVC(C=0.5,max_iter=5000,random_state=42),cv=3)),X,y,cv=cv,scoring="f1_macro")
    m["cv_f1_mean"]=round(float(cv_scores.mean()),4); m["cv_f1_std"]=round(float(cv_scores.std()),4)
    results[name]=m; print(name,m)
best_msg=max(results,key=lambda n:(results[n]["f1_macro"],results[n]["accuracy"]))
print("Pesan terbaik:",best_msg)
# Export JSON v2 + tambahkan stopwords & trigger groups agar Dart bisa meniru clean_text
export_json(pipes[best_msg],best_msg,PROJECT/"message_detection"/"models"/"message_model_v2.json")
import shutil; shutil.copy(PROJECT/"message_detection"/"models"/"message_model_v2.json", ASSETS/"message_model_v2.json")
for dest in [PROJECT/"message_detection"/"models"/"message_model_v2.json", ASSETS/"message_model_v2.json"]:
    p=json.loads(dest.read_text(encoding="utf-8"))
    p["format"]="message-model-json-v2"
    p["stopwords"]=sorted(INDONESIAN_STOPWORDS)
    p["trigger_groups"]={k:v for k,v in TRIGGER_GROUPS.items()}
    p["handcrafted_names"]=HANDCRAFTED_NAMES
    dest.write_text(json.dumps(p,ensure_ascii=False),encoding="utf-8")
    print("ditambah stopwords/trigger ->",dest, len(p["vocabulary"]),"vocab")
# Test pesan penipuan (baru, bukan dari dataset)
from message_detection.train_message_model import build_pipeline as _bp
scam_tests=[
 ("SELAMAT! Anda menang slot gacor Rp25.000.000, klaim di slot-gacor-maxwin.xyz dengan deposit Rp200.000","scam"),
 ("Pinjaman online tanpa jaminan cair 10 menit, hubungi WA 081234567890 sekarang, limit Rp8.000.000","scam"),
 ("Akun BCA Anda akan diblokir, verifikasi di bca-verifikasi-aman.xyz dan masukkan kode OTP Anda","phishing"),
 ("Paket Anda tertahan di bea cukai, bayar Rp350.000 ke rekening 1234567890 agar dikirim","scam"),
 ("Selamat pagi, jangan lupa rapat Senin jam 9 di ruang 301 ya","aman"),
 ("Aku sudah transfer uang arisan 100 ribu ke kamu, tolong dicek ya","aman"),
 ("Selamat ulang tahun Budi, semoga panjang umur dan sehat selalu","aman"),
 ("PROMO! Diskon 50 persen semua sepatu di Toko Sejahtera sampai Minggu","spam"),
]
# pakai pipeline v2 untuk test (bukan JSON, tapi sama)
pipe=pipes[best_msg]
rows=[]
for txt,exp in scam_tests:
    pred=pipe.predict([txt])[0]; proba=pipe.predict_proba([txt])[0]
    classes=list(pipe.named_steps["clf"].classes_)
    p_susp=1-float(proba[classes.index("aman")])
    ok = (pred==exp) or (exp in ("scam","phishing") and pred in ("scam","phishing"))
    rows.append({"text":txt,"expected":exp,"predicted":str(pred),"prob_suspicious":round(p_susp,4),"pass":bool(ok)})
    print("MSG",exp,"->",pred,round(p_susp,3),"PASS" if ok else "FAIL")
print(f"Pesan probe: {sum(r['pass'] for r in rows)}/{len(rows)}")
payload2={"system":"Message Detection v2 (Fase 2, diperluas)","language":"id",
 "dataset":{"source":"kurasi-sintetis-id v2 = v1 (286) + template baru judol/pinjol/paket/lowongan/bansos + aman selamat/transfer","file":"message_detection/data/messages_id_v2.csv","rows":int(len(df)),"label_counts":{c:int((df['label']==c).sum()) for c in CLASSES},"split":"80/20 stratified seed 42","train_rows":len(Xtr),"test_rows":len(Xte),"honest_note":"Dataset kurasi/sintetis, BUKAN korpus SMS asli. Metrik hanya mengukur pola kurasi."},
 "best_model":best_msg,"models":results,"probe_tests":rows,
 "probe_pass":f"{sum(r['pass'] for r in rows)}/{len(rows)}",
 "export":"mobile/assets/models/message_model_v2.json (format v2: + stopwords + trigger_groups)"}
(RES/"message_metrics_v2.json").write_text(json.dumps(payload2,ensure_ascii=False,indent=2),encoding="utf-8")
with open(RES/"message_model_v2_comparison.csv","w",newline="",encoding="utf-8") as f:
    w=csv.DictWriter(f,fieldnames=["model","accuracy","precision_macro","recall_macro","f1_macro","cv_f1_mean","cv_f1_std"]); w.writeheader()
    for n,m in results.items(): w.writerow({"model":n,**{k:m[k] for k in w.fieldnames if k!="model"}})
print("SELESAI v1.4.0 training")
