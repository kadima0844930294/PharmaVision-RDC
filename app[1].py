from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import sqlite3, os, math
from datetime import date, datetime, timedelta
import numpy as np
from sklearn.ensemble import RandomForestClassifier

app = Flask(__name__)
app.secret_key = "changez-cette-cle-en-production"
BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "pharmavision.db")

def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; c.execute("PRAGMA foreign_keys=ON"); return c

def init_db():
    c=db(); c.executescript("""
    CREATE TABLE IF NOT EXISTS pharmacies(id INTEGER PRIMARY KEY AUTOINCREMENT,nom TEXT NOT NULL,adresse TEXT NOT NULL,latitude REAL NOT NULL,longitude REAL NOT NULL,telephone TEXT,ouverte INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS medicaments(id INTEGER PRIMARY KEY AUTOINCREMENT,nom TEXT NOT NULL,dosage TEXT,forme TEXT,categorie TEXT);
    CREATE TABLE IF NOT EXISTS lots(id INTEGER PRIMARY KEY AUTOINCREMENT,medicament_id INTEGER NOT NULL,pharmacie_id INTEGER NOT NULL,numero_lot TEXT UNIQUE NOT NULL,quantite_initiale INTEGER NOT NULL,quantite_disponible INTEGER NOT NULL,date_peremption TEXT NOT NULL,prix_achat REAL DEFAULT 0,prix_vente REAL NOT NULL,vente_moyenne_jour REAL DEFAULT 2,FOREIGN KEY(medicament_id) REFERENCES medicaments(id),FOREIGN KEY(pharmacie_id) REFERENCES pharmacies(id));
    CREATE TABLE IF NOT EXISTS ventes(id INTEGER PRIMARY KEY AUTOINCREMENT,reference TEXT UNIQUE NOT NULL,pharmacie_id INTEGER NOT NULL,total REAL NOT NULL,date_vente TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS utilisateurs(id INTEGER PRIMARY KEY AUTOINCREMENT,nom TEXT NOT NULL,email TEXT UNIQUE NOT NULL,mot_de_passe TEXT NOT NULL,role TEXT DEFAULT 'pharmacien',pharmacie_id INTEGER);
    CREATE TABLE IF NOT EXISTS personnel(id INTEGER PRIMARY KEY AUTOINCREMENT,nom TEXT NOT NULL,fonction TEXT NOT NULL,telephone TEXT,statut TEXT DEFAULT 'Actif');
    CREATE TABLE IF NOT EXISTS alertes(id INTEGER PRIMARY KEY AUTOINCREMENT,lot_id INTEGER NOT NULL,type TEXT NOT NULL,message TEXT NOT NULL,statut TEXT DEFAULT 'non_lue',date_creation TEXT DEFAULT CURRENT_TIMESTAMP);
    """)
    if c.execute("SELECT COUNT(*) FROM pharmacies").fetchone()[0]==0:
        c.executemany("INSERT INTO pharmacies(nom,adresse,latitude,longitude,telephone,ouverte) VALUES(?,?,?,?,?,?)",[("Pharmacie La Grâce","Diulu, Mbuji-Mayi",-6.138,23.589,"+243 81 234 56 78",1),("Pharmacie du Centre","Kanshi, Mbuji-Mayi",-6.145,23.596,"+243 97 456 21 10",1),("Pharmacie Espoir","Bipemba, Mbuji-Mayi",-6.127,23.603,"+243 99 508 45 32",0)])
        c.executemany("INSERT INTO medicaments(nom,dosage,forme,categorie) VALUES(?,?,?,?)",[("Paracétamol","500 mg","Comprimé","Antalgique"),("Amoxicilline","500 mg","Gélule","Antibiotique"),("Artemether + Lumefantrine","20/120 mg","Comprimé","Antipaludéen"),("Ibuprofène","400 mg","Comprimé","Anti-inflammatoire"),("Ceftriaxone","1 g","Injectable","Antibiotique")])
        today=date.today()
        values=[(1,1,"PCM-2608",200,184,(today+timedelta(days=250)).isoformat(),2000,2500,5),(2,1,"AMX-118",100,23,(today+timedelta(days=24)).isoformat(),5000,6500,1),(3,3,"AL-440",120,71,(today+timedelta(days=16)).isoformat(),6500,8000,2),(4,2,"IBU-992",150,96,(today+timedelta(days=183)).isoformat(),2600,3500,4),(5,3,"CTX-071",50,8,(today-timedelta(days=5)).isoformat(),6000,7500,.5),(1,2,"PCM-441",100,62,(today+timedelta(days=126)).isoformat(),1900,2400,3)]
        c.executemany("INSERT INTO lots(medicament_id,pharmacie_id,numero_lot,quantite_initiale,quantite_disponible,date_peremption,prix_achat,prix_vente,vente_moyenne_jour) VALUES(?,?,?,?,?,?,?,?,?)",values)
        c.executemany("INSERT INTO ventes(reference,pharmacie_id,total) VALUES(?,?,?)",[("VNT-1048",1,18500),("VNT-1047",1,6500),("VNT-1046",1,32000)])
        c.executemany("INSERT INTO personnel(nom,fonction,telephone) VALUES(?,?,?)",[("Grace Mbuyi","Pharmacienne","+243 81 000 00 01"),("Daniel Kabeya","Agent de caisse","+243 81 000 00 02"),("Sylvain Tuba","Gestionnaire","+243 81 000 00 03")])
    c.commit(); c.close()

def expiry_info(expiry,stock=0,daily=2,price=0):
    days=(datetime.strptime(expiry,"%Y-%m-%d").date()-date.today()).days
    projected=max(0,stock-daily*max(days,0))
    risk=100 if days<0 else min(99,round(projected/max(stock,1)*100))
    status="Expiré" if days<0 else "Critique" if days<=30 else "À surveiller" if days<=90 else "Valide"
    advice="Retirer immédiatement du stock" if days<0 else "Promotion ou transfert conseillé" if risk>=60 else "Limiter les commandes" if risk>=30 else "Vente normale selon FEFO"
    return dict(days=days,risk=risk,status=status,advice=advice,exposed=round(projected*price))

# Modèle IA local : il apprend sur des scénarios de stock, rythme de vente,
# jours restants, distance, prix et ouverture.
def train_ai():
    rng=np.random.default_rng(42); X=[]; y=[]
    for _ in range(1200):
        stock=rng.integers(1,500); daily=rng.uniform(.2,15); days=rng.integers(1,730); distance=rng.uniform(.1,25); price=rng.uniform(500,30000); opened=rng.integers(0,2)
        good=(stock/daily <= days*.9) and distance<12 and opened==1
        X.append([stock,daily,days,distance,price/10000,opened]); y.append(int(good))
    model=RandomForestClassifier(n_estimators=120,max_depth=9,random_state=42); model.fit(X,y); return model

AI_MODEL=train_ai()
def haversine(a,b,c,d):
    r=6371; p1,p2=math.radians(a),math.radians(c); dp=math.radians(c-a); dl=math.radians(d-b); x=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2; return r*2*math.atan2(math.sqrt(x),math.sqrt(1-x))

def all_lots():
    c=db(); rows=c.execute("""SELECT l.*,m.nom,m.dosage,m.forme,m.categorie,p.nom pharmacie,p.adresse,p.latitude,p.longitude,p.telephone,p.ouverte FROM lots l JOIN medicaments m ON m.id=l.medicament_id JOIN pharmacies p ON p.id=l.pharmacie_id ORDER BY l.date_peremption""").fetchall(); c.close()
    result=[]
    for r in rows:
        x=dict(r); x.update(expiry_info(x['date_peremption'],x['quantite_disponible'],x['vente_moyenne_jour'],x['prix_vente'])); result.append(x)
    return result

@app.route("/")
def home(): return render_template("page.html",page="accueil")
@app.route("/tableau-de-bord")
def dashboard(): return render_template("page.html",page="dashboard",lots=all_lots())
@app.route("/recherche",methods=["GET","POST"])
def search():
    q=request.values.get("q","").strip(); lat=float(request.values.get("lat",-6.138)); lng=float(request.values.get("lng",23.589)); results=[]
    if q:
        for x in all_lots():
            if q.lower() in (x['nom']+" "+x['dosage']).lower() and x['quantite_disponible']>0 and x['days']>=0:
                dist=haversine(lat,lng,x['latitude'],x['longitude']); features=[[x['quantite_disponible'],x['vente_moyenne_jour'],x['days'],dist,x['prix_vente']/10000,x['ouverte']]]
                proba=float(AI_MODEL.predict_proba(features)[0][1]); proximity=1/(1+dist); score=.65*proba+.35*proximity
                x.update(distance=round(dist,1),ai_score=round(score*100),reason="Très proche et bon stock" if dist<2 and x['quantite_disponible']>30 else "Stock disponible et lot valide"); results.append(x)
        results.sort(key=lambda z:z['ai_score'],reverse=True)
    return render_template("page.html",page="recherche",q=q,results=results)
@app.route("/medicaments")
def medicines(): return render_template("page.html",page="medicaments",lots=all_lots())
@app.route("/peremptions")
def expiry(): return render_template("page.html",page="peremptions",lots=[x for x in all_lots() if x['days']<=90])
@app.route("/alertes-ia")
def ai_alerts(): return render_template("page.html",page="peremptions",lots=[x for x in all_lots() if x['days']<=90])
@app.route("/pharmacies")
def pharmacy_list():
    c=db(); rows=c.execute("SELECT * FROM pharmacies").fetchall(); c.close(); return render_template("page.html",page="pharmacies",pharmacies=rows)
@app.route("/ventes",methods=["GET","POST"])
def sales():
    if request.method=="POST":
        c=db(); ref="VNT-"+datetime.now().strftime("%H%M%S"); c.execute("INSERT INTO ventes(reference,pharmacie_id,total) VALUES(?,?,?)",(ref,1,float(request.form['total']))); c.commit(); c.close(); flash("Vente enregistrée avec succès.","success"); return redirect(url_for("sales"))
    c=db(); rows=c.execute("SELECT v.*,p.nom pharmacie FROM ventes v JOIN pharmacies p ON p.id=v.pharmacie_id ORDER BY v.id DESC").fetchall(); c.close(); return render_template("page.html",page="ventes",ventes=rows)
@app.route("/personnel",methods=["GET","POST"])
def staff():
    if request.method=="POST":
        c=db(); c.execute("INSERT INTO personnel(nom,fonction,telephone) VALUES(?,?,?)",(request.form['nom'],request.form['fonction'],request.form.get('telephone',''))); c.commit(); c.close(); flash("Employé ajouté avec succès.","success"); return redirect(url_for("staff"))
    c=db(); rows=c.execute("SELECT * FROM personnel ORDER BY id DESC").fetchall(); c.close(); return render_template("page.html",page="personnel",personnel=rows)
@app.route("/connexion",methods=["GET","POST"])
def login():
    if request.method=="POST": flash("Connexion de démonstration réussie.","success"); return redirect(url_for("dashboard"))
    return render_template("page.html",page="connexion")
@app.route("/inscription-pharmacie",methods=["GET","POST"])
def register():
    if request.method=="POST":
        c=db(); c.execute("INSERT INTO pharmacies(nom,adresse,latitude,longitude,telephone) VALUES(?,?,?,?,?)",(request.form['nom'],request.form['adresse'],request.form.get('latitude',-6.138),request.form.get('longitude',23.589),request.form.get('telephone'))); c.commit(); c.close(); flash("Pharmacie enregistrée avec succès.","success"); return redirect(url_for("pharmacy_list"))
    return render_template("page.html",page="inscription")
@app.route("/api/recherche")
def api_search(): return jsonify(message="Utilisez /recherche?q=Paracetamol")

if __name__=="__main__":
    init_db(); app.run(debug=True,host="0.0.0.0",port=5000)
