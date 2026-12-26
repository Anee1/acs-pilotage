"""Rapport mensuel de pilotage pour la direction d'ACS.

Produit automatiquement, chaque mois, à partir des mêmes rapprochements que l'application.
Usage : python rapport_mensuel.py 2026-11
Conçu et réalisé par Anée Marcel. Données fictives.
"""
import io
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import calculs

NUIT, NUIT2, ROUGE, BLEU, SABLE, GRIS, FILET, ENCRE = "#0B1F35", "#163B65", "#D8123C", "#3B82C4", "#B89A60", "#536174", "#E2E8F0", "#172334"
MOIS_L = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
MOIS_C = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
plt.rcParams.update({"font.family": "Inter", "font.size": 9, "axes.edgecolor": "#C3CEDB", "axes.labelcolor": GRIS,
                     "xtick.color": GRIS, "ytick.color": GRIS, "axes.spines.top": False, "axes.spines.right": False,
                     "svg.fonttype": "none"})


# ---------- Mise en forme ----------
def n0(v):
    return f"{v:,.0f}".replace(",", "\u202f")


def m1(v):
    return f"{v / 1e6:,.1f}".replace(",", "\u202f").replace(".", ",") + " M"


def p1(v):
    return "—" if v is None or pd.isna(v) else f"{v:.1f}".replace(".", ",") + " %"


def mc(m):
    a, mo = m.split("-")
    return f"{MOIS_C[int(mo) - 1]}\n{a}"


def svg(fig):
    b = io.StringIO()
    fig.savefig(b, format="svg", bbox_inches="tight", transparent=True)
    plt.close(fig)
    t = b.getvalue()
    return t[t.index("<svg"):]


def axe_m(ax):
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}".replace(",", " ")))
    ax.grid(axis="y", color="#EDF1F6", linewidth=0.8)
    ax.set_axisbelow(True)


def barres_groupees(cats, series, largeur=7.0, hauteur=2.6, etiquettes=True, unite="M"):
    fig, ax = plt.subplots(figsize=(largeur, hauteur))
    x = np.arange(len(cats))
    w = 0.8 / len(series)
    for i, (nom, vals, coul) in enumerate(series):
        v = np.array(vals, dtype=float) / (1e6 if unite == "M" else 1)
        b = ax.bar(x + (i - (len(series) - 1) / 2) * w, v, w * 0.92, color=coul, label=nom)
        if etiquettes:
            for r, val in zip(b, v):
                ax.text(r.get_x() + r.get_width() / 2, r.get_height(), (f"{val:,.1f}" if unite == "M" else f"{val:.0f}").replace(",", " ").replace(".", ","),
                        ha="center", va="bottom", fontsize=7, color=ENCRE)
    ax.set_xticks(x, cats)
    axe_m(ax)
    ax.set_ylabel("Millions de FCFA" if unite == "M" else unite)
    ax.legend(frameon=False, loc="upper left", ncol=len(series), bbox_to_anchor=(0, 1.15))
    return svg(fig)


def barres_h(labels, vals, couleurs, fmt, largeur=7.0, hauteur=None, pas=0.32):
    hauteur = hauteur or pas * len(labels) + 0.4
    fig, ax = plt.subplots(figsize=(largeur, hauteur))
    y = np.arange(len(labels))[::-1]
    ax.barh(y, vals, color=couleurs, height=0.62)
    m = max(vals) if len(vals) else 1
    for yy, v in zip(y, vals):
        ax.text(v + m * 0.01, yy, fmt(v), va="center", fontsize=8, color=ENCRE)
    ax.set_yticks(y, labels)
    ax.set_xlim(0, m * 1.22)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    return svg(fig)


# ---------- Calcul du rapport ----------
def construire(mois):
    D = calculs.charger()
    QA, AV, EQ, SP, PV, CL, POL = (D[k] for k in ["commissions", "avis", "encaissements", "sinistralite", "points", "clients", "polices"])
    an, mo = map(int, mois.split("-"))
    debut, fin = pd.Timestamp(an, mo, 1), pd.Timestamp(an, mo, 1) + pd.offsets.MonthEnd(0)
    resp = CL.set_index("id_client").producteur
    EQ = EQ.assign(responsable=EQ.id_client.map(resp))

    # ----- Primes : le mois, et le cumul de janvier au mois du rapport
    ytd = (EQ.date_echeance >= pd.Timestamp(an, 1, 1)) & (EQ.date_echeance <= fin)
    du_mois = (EQ.date_echeance >= debut) & (EQ.date_echeance <= fin)
    pm, py = EQ[du_mois], EQ[ytd]
    primes = dict(emises_m=pm.prime_ttc.sum(), enc_m=pm.encaisse.sum(), emises_y=py.prime_ttc.sum(), enc_y=py.encaisse.sum())
    primes["reste_m"] = primes["emises_m"] - primes["enc_m"]
    primes["reste_y"] = primes["emises_y"] - primes["enc_y"]
    mois12 = [str(p) for p in pd.period_range(end=pd.Period(mois, "M"), periods=12, freq="M")]
    t12 = EQ.assign(m=EQ.date_echeance.dt.to_period("M").astype(str)).groupby("m").agg(emises=("prime_ttc", "sum"), enc=("encaisse", "sum")).reindex(mois12).fillna(0)
    par_branche = py.groupby("branche").agg(quittances=("num_quittance", "size"), emises=("prime_ttc", "sum"), enc=("encaisse", "sum"))
    par_branche["reste"] = par_branche.emises - par_branche.enc
    par_branche["taux"] = par_branche.enc / par_branche.emises * 100
    par_branche = par_branche.sort_values("emises", ascending=False)
    par_resp = py.groupby("responsable").agg(clients=("id_client", "nunique"), emises=("prime_ttc", "sum"), enc=("encaisse", "sum"))
    par_resp["reste"] = par_resp.emises - par_resp.enc
    par_resp["taux"] = par_resp.enc / par_resp.emises * 100
    retard = py[(py.statut == "Non encaissée") & (py.date_echeance < fin - pd.Timedelta(days=30))]
    retard = retard.sort_values("prime_ttc", ascending=False).head(6)

    # ----- Commissions : commissions échues dont la prime a été encaissée par l'assureur en 2026
    e = QA[QA.echue & (QA.annee == an)]
    av_y = AV[AV.periode.str.startswith(str(an))].copy()
    av_y["manque"] = np.select([av_y.statut == "Crédit non retrouvé", av_y.statut == "Virement inférieur", av_y.statut == "Détail incomplet"],
                               [av_y.montant_annonce, av_y.montant_annonce - av_y.credit_bancaire, av_y.montant_annonce - av_y.total_fichier], 0)
    com = dict(dues=e.commission_due.sum(), recues=e.commission_recue.sum())
    com["ecart_q"] = e.ecart.clip(lower=0).sum()
    com["ecart_p"] = av_y.manque.sum()
    com["ecart"] = com["ecart_q"] + com["ecart_p"]
    com["taux"] = com["recues"] / com["dues"] * 100
    av_m = AV[(AV.date_email >= debut) & (AV.date_email <= fin)]
    com.update(avis_m=len(av_m), annonce_m=av_m.montant_annonce.sum(), credit_m=av_m.credit_bancaire.sum(), avis_m_ok=int((av_m.statut == "Conforme").sum()))
    tm = QA[QA.echue].groupby("mois").agg(dues=("commission_due", "sum"), recues=("commission_recue", "sum")).reindex(mois12).fillna(0)
    noms = {"Non reçue": "Commission non reçue après échéance", "Taux inférieur": "Taux inférieur à la convention",
            "Reprise par l'assureur": "Reprise sans annulation du contrat", "Écart de montant": "Montant reçu différent du montant dû"}
    orig = e[e.statut.isin(list(noms))].groupby("statut").ecart.apply(lambda s: s.clip(lower=0).sum()).rename(index=noms)
    orig = pd.concat([orig, av_y[av_y.manque > 0].groupby("statut").manque.sum().rename(index={
        "Crédit non retrouvé": "Paiement annoncé, non retrouvé en banque", "Virement inférieur": "Virement inférieur à l'avis",
        "Détail incomplet": "Détail Excel incomplet"})])
    orig = orig[orig > 0].sort_values(ascending=False)

    ass = e.groupby("assureur").agg(dues=("commission_due", "sum"), recues=("commission_recue", "sum"),
                                    ecart=("ecart", lambda s: s.clip(lower=0).sum()), conformes=("statut", lambda s: (s == "Conforme").mean() * 100))
    ass["ecart"] += av_y.groupby("assureur").manque.sum().reindex(ass.index).fillna(0)
    ass["ecart_pct"] = ass.ecart / ass.dues * 100
    ass["avis_ok"] = av_y.groupby("assureur").statut.apply(lambda s: f"{(s == 'Conforme').sum()} sur {len(s)}")
    ass["non_recues"] = e[e.statut == "Non reçue"].groupby("assureur").size().reindex(ass.index).fillna(0).astype(int)
    pay = e[e.commission_recue > 0]
    ass["taux_conv"] = pay.groupby("assureur").commission_due.sum() / pay.groupby("assureur").prime_nette.sum() * 100
    ass["taux_paye"] = pay.groupby("assureur").commission_recue.sum() / pay.groupby("assureur").prime_nette.sum() * 100

    # ----- Points à traiter
    fpv = PV[PV.categorie != "Suivi administratif"].copy()
    adm = PV[PV.categorie == "Suivi administratif"]
    fpv["depuis"] = (calculs.ASOF - fpv.date).dt.days
    fpv["tranche"] = pd.cut(fpv.depuis, [-1, 30, 90, 10_000], labels=["Moins de 30 jours", "De 31 à 90 jours", "Plus de 90 jours"])
    nouveaux = fpv[(fpv.date >= debut) & (fpv.date <= fin)]
    pol_cli = POL.set_index("num_police").id_client
    q_pol = QA.drop_duplicates("num_quittance").set_index("num_quittance").num_police
    def client_de(ref):
        ref = str(ref)
        return pol_cli.get(q_pol.get(ref, ref))
    fpv["client"] = fpv.reference.map(client_de)
    fpv["responsable"] = fpv.client.map(resp)

    # ----- Traçabilité des encaissements à rapprocher
    enc = calculs._rd("encaissements.csv", ["date"]).drop_duplicates("num_quittance").set_index("num_quittance")
    chq = calculs._rd("registre_cheques.csv", ["date_reception"]).drop_duplicates("num_quittance").set_index("num_quittance")
    qinfo = EQ.drop_duplicates("num_quittance").set_index("num_quittance")
    trace = []
    for r in fpv[fpv.categorie == "Encaissements"].itertuples():
        q = str(r.reference); x = qinfo.loc[q] if q in qinfo.index else None
        en = enc.loc[q] if q in enc.index else None
        ch = chq.loc[q] if q in chq.index else None
        trace.append({"point": r.point, "client": x.id_client if x is not None else "", "responsable": x.responsable if x is not None else "",
                      "contrat": x.num_police if x is not None else "", "assureur": r.assureur, "quittance": q,
                      "echeance": x.date_echeance if x is not None else pd.NaT, "montant": r.montant,
                      "recu": en.num_recu if en is not None else "", "date_enc": en.date if en is not None else pd.NaT,
                      "moyen": en.moyen if en is not None else "", "encaisse_par": en.agent if en is not None else "",
                      "cheque": str(ch.num_cheque) if ch is not None else "", "banque": ch.banque_tireur if ch is not None else "",
                      "depuis": r.depuis, "action": r.action})
    trace = pd.DataFrame(trace)

    # ----- Sinistralité
    sp_a = SP.groupby("assureur").agg(contrats=("num_police", "size"), primes=("prime_acquise", "sum"), nb=("nb_sinistres", "sum"), charge=("charge", "sum"))
    sp_a["sp"] = sp_a.charge / sp_a.primes * 100
    sp_b = SP.groupby("branche").agg(contrats=("num_police", "size"), primes=("prime_acquise", "sum"), nb=("nb_sinistres", "sum"), charge=("charge", "sum"))
    sp_b["sp"] = sp_b.charge / sp_b.primes * 100
    sp_p = SP.assign(sp=(SP.charge / SP.prime_acquise * 100).where(SP.prime_acquise > 0)).set_index("num_police").sp

    # ----- Renouvellements des trois prochains mois, contrat par contrat
    conv = D["conventions"].set_index(["assureur", "branche"]).taux_pct
    prochains = [(an + (mo + k - 1) // 12, (mo + k - 1) % 12 + 1) for k in (2, 3, 4)]
    lignes = []
    for r in POL.itertuples():
        for (a, m) in prochains:
            if r.date_effet.month == m:
                j = min(r.date_effet.day, 28)
                lignes.append({"echeance": pd.Timestamp(a, m, j), "contrat": r.num_police, "client": r.id_client, "responsable": r.producteur,
                               "assureur": r.assureur, "branche": r.branche, "prime": r.prime_annuelle_nette,
                               "commission": r.prime_annuelle_nette * conv.get((r.assureur, r.branche), 0) / 100, "sp": sp_p.get(r.num_police)})
    ren = pd.DataFrame(lignes).sort_values("echeance")
    ren["mois"] = ren.echeance.dt.month.map(lambda m: MOIS_L[m - 1]) + " " + ren.echeance.dt.year.astype(str)
    ren["signal"] = np.where(ren.sp >= 80, "Sinistralité élevée : préparer le dossier", np.where(ren.sp.isna() & (ren.branche == "Vie et IFC"), "", "Renouvellement standard"))
    ren_m = ren.groupby("mois", sort=False).agg(contrats=("contrat", "size"), primes=("prime", "sum"), commissions=("commission", "sum"),
                                                 vigilance=("sp", lambda s: int((s >= 80).sum())))

    return dict(mois=mois, titre_mois=f"{MOIS_L[mo - 1]} {an}", nom_mois=MOIS_L[mo - 1], an=an, primes=primes, t12=t12, par_branche=par_branche,
                par_resp=par_resp, retard=retard, com=com, tm=tm, orig=orig, ass=ass, fpv=fpv, adm=adm, nouveaux=nouveaux, trace=trace,
                sp_a=sp_a, sp_b=sp_b, ren=ren, ren_m=ren_m)


# ---------- Mise en page ----------
CSS = f"""
@page {{ size: A4; margin: 0 0 13mm 0; }}
@page :first {{ margin: 0; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: Inter, sans-serif; color: {ENCRE}; font-size: 9.5pt; line-height: 1.45; }}
.page {{ width: 210mm; padding: 0 14mm 4mm; position: relative; break-after: page; }}
.page.couv {{ height: 297mm; overflow: hidden; }}
thead {{ display: table-header-group; }} tr {{ break-inside: avoid; }}
h2 {{ break-after: avoid; }} .graph, .kpis, .message, .carte {{ break-inside: avoid; }}
.tete {{ background: {NUIT}; color: #fff; margin: 0 -14mm 7mm; padding: 9mm 14mm 6mm; border-top: 3mm solid {ROUGE}; }}
.tete .sur {{ color: #FF8FA3; font-size: 7.5pt; letter-spacing: .14em; text-transform: uppercase; font-weight: 600; margin: 0; }}
.tete h1 {{ margin: 2mm 0 1mm; font-size: 19pt; font-weight: 700; letter-spacing: -.01em; }}
.tete p {{ margin: 0; color: #C3CEDB; font-size: 9pt; }}
.num {{ float: right; font-size: 8pt; color: #C3CEDB; margin-top: 1mm; }}
h2 {{ font-size: 11.5pt; margin: 5mm 0 2mm; color: {NUIT}; font-weight: 700; display: flex; align-items: center; gap: 2.5mm; }}
h2::before {{ content: ""; width: 2.6mm; height: 2.6mm; border-radius: .6mm; background: {ROUGE}; }}
.kpis {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 3mm; }}
.kpis.k4 {{ grid-template-columns: repeat(4, 1fr); }}
.kpi {{ border: .3mm solid {FILET}; border-radius: 1.5mm; padding: 3mm 3.5mm; background: #fff; }}
.kpi .l {{ color: {GRIS}; font-size: 7.8pt; margin: 0; }}
.kpi .v {{ font-size: 16pt; font-weight: 700; margin: .5mm 0 0; color: {NUIT}; font-variant-numeric: tabular-nums; }}
.kpi .s {{ color: {GRIS}; font-size: 7.5pt; margin: .5mm 0 0; }}
.kpi.alerte {{ border-color: {ROUGE}; }} .kpi.alerte .v {{ color: {ROUGE}; }}
.message {{ background: #F5F7FA; border-radius: 1.5mm; padding: 3.5mm 4.5mm; margin: 2mm 0; }}
.message ol, .message ul {{ margin: 0; padding-left: 5mm; }} .message li {{ margin: 1.2mm 0; }}
.message b {{ color: {NUIT}; }}
table {{ width: 100%; border-collapse: collapse; font-size: 8.2pt; font-variant-numeric: tabular-nums; }}
th {{ text-align: left; font-weight: 600; color: {GRIS}; border-bottom: .4mm solid {NUIT}; padding: 1.6mm 1.5mm; }}
td {{ border-bottom: .2mm solid {FILET}; padding: 1.5mm 1.5mm; vertical-align: top; white-space: nowrap; }}
td.w {{ white-space: normal; }} table.petit {{ font-size: 7.4pt; }} table.petit td, table.petit th {{ padding: 1.3mm 1.1mm; }}
td.n, th.n {{ text-align: right; white-space: nowrap; }}
tr.total td {{ font-weight: 700; border-top: .4mm solid {NUIT}; border-bottom: none; }}
.rouge {{ color: {ROUGE}; font-weight: 600; }}
.note {{ color: {GRIS}; font-size: 7.8pt; margin: 1.5mm 0; }}
.grille {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5mm; }}
.graph svg {{ width: 100%; height: auto; }}
.pied {{ display: none; position: absolute; bottom: 6mm; left: 14mm; right: 14mm; border-top: .2mm solid {FILET}; padding-top: 2mm; font-size: 7pt; color: {GRIS}; display: flex; justify-content: space-between; }}
.couv {{ background: {NUIT}; color: #fff; padding: 0; }}
.couv .bande {{ height: 6mm; background: {ROUGE}; }}
.couv .corps {{ padding: 40mm 18mm 0; }}
.couv .sur {{ color: #FF8FA3; letter-spacing: .16em; text-transform: uppercase; font-size: 9pt; font-weight: 600; }}
.couv h1 {{ font-size: 32pt; line-height: 1.1; margin: 6mm 0 4mm; font-weight: 700; }}
.couv .mois {{ font-size: 16pt; color: #C3CEDB; margin: 0 0 18mm; }}
.couv .sommaire {{ border-top: .3mm solid #2B4A6F; padding-top: 6mm; color: #C3CEDB; font-size: 10.5pt; line-height: 2; }}
.couv .sommaire b {{ color: #fff; font-weight: 600; display: inline-block; width: 12mm; }}
.couv .bas {{ position: absolute; bottom: 16mm; left: 18mm; right: 18mm; color: #8FA3B8; font-size: 8.5pt; }}
.couv .bas b {{ color: #fff; }}
.couv img {{ height: 16mm; background: #fff; padding: 2.5mm 4mm; border-radius: 1.5mm; }}
.carte {{ border: .3mm solid {FILET}; border-radius: 1.5mm; padding: 3mm 3.5mm; }}
.carte h3 {{ margin: 0 0 1.5mm; font-size: 10pt; color: {NUIT}; }}
.carte dl {{ display: grid; grid-template-columns: 1fr auto; margin: 0; row-gap: .8mm; font-size: 8.3pt; }}
.carte dt {{ color: {GRIS}; }} .carte dd {{ margin: 0; text-align: right; font-variant-numeric: tabular-nums; font-weight: 600; }}
.bloc {{ margin: 3mm 0 1.5mm; font-size: 8pt; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: {ROUGE}; }}
.pastille {{ display: inline-block; padding: .2mm 2mm; border-radius: 1mm; font-size: 7.5pt; background: #F5F7FA; }}
"""


def kpi(label, valeur, sous="", alerte=False):
    return f'<div class="kpi{" alerte" if alerte else ""}"><p class="l">{label}</p><p class="v">{valeur}</p><p class="s">{sous}</p></div>'


def page(num, titre, sous_titre, corps, R):
    return (f'<section class="page"><div class="tete"><span class="num">Fiche {num}</span><p class="sur">ACS · Rapport mensuel de pilotage · {R["titre_mois"]}</p>'
            f'<h1>{titre}</h1><p>{sous_titre}</p></div>{corps}'
            f'</section>')


def d(v):
    return "" if pd.isna(v) else pd.Timestamp(v).strftime("%d/%m/%Y")


def cellule(c):
    if pd.isna(c) if not isinstance(c, str) else c in ("nan", "None"):
        c = ""
    c = str(c)
    if c.startswith(">"):
        return f'<td class="n">{c[1:]}</td>'
    return f'<td class="w">{c}</td>' if len(c) > 24 and "<span" not in c else f"<td>{c}</td>"


def tab(entetes, lignes, total=None, classe=""):
    th = "".join(f'<th class="n">{h[1:]}</th>' if h.startswith(">") else f"<th>{h}</th>" for h in entetes)
    corps = "".join("<tr>" + "".join(cellule(c) for c in l) + "</tr>" for l in lignes)
    if total:
        corps += '<tr class="total">' + "".join(cellule(c) for c in total) + "</tr>"
    return f'<table class="{classe}"><thead><tr>{th}</tr></thead><tbody>{corps}</tbody></table>'


def html(R, logo_b64=""):
    P, C, A = R["primes"], R["com"], R["ass"]
    fpv, nouveaux, T, ren = R["fpv"], R["nouveaux"], R["trace"], R["ren"]
    nm, an = R["nom_mois"], R["an"]
    pire = A.ecart_pct.idxmax()
    sp_a = R["sp_a"]; sp_max = sp_a.sp.idxmax()
    chq = T[T.point.str.startswith("Chèque client en attente")]
    imp = T[T.point.str.startswith("Chèque client revenu")]
    caisse = T[T.point.str.contains("rapprocher avec la banque")]
    enc_pts = fpv[fpv.categorie == "Encaissements"]
    com_pts = fpv[fpv.categorie.isin(["Contrats", "Commissions", "Paiements"])]
    vieux = fpv[fpv.tranche == "Plus de 90 jours"]
    premier_mois = ren.mois.iloc[0]
    ren1 = ren[ren.mois == premier_mois]
    bloc = lambda t: f'<p class="bloc">{t}</p>'

    # --- Couverture
    logo = f'<img src="data:image/png;base64,{logo_b64}">' if logo_b64 else ""
    out = [f'''<section class="page couv"><div class="bande"></div><div class="corps">{logo}
<p class="sur" style="margin-top:14mm">Rapport mensuel de pilotage</p><h1>Primes, commissions<br>et points à traiter</h1>
<p class="mois">{R["titre_mois"].capitalize()} · arrêté au 20 décembre 2026</p>
<div class="sommaire"><b>01</b>Synthèse et décisions proposées<br><b>02</b>Primes émises et encaissées<br><b>03</b>Commissions<br>
<b>04</b>Commissions par assureur<br><b>05</b>Points à traiter<br><b>06</b>Encaissements à retracer<br><b>07</b>Commissions à régulariser : le détail<br>
<b>08</b>Sinistralité<br><b>09</b>Renouvellements à préparer</div></div>
<div class="bas">Document produit automatiquement par l'outil de pilotage, à partir des exports du logiciel de gestion, des relevés bancaires,
des avis et fichiers de commissions des assureurs. Les mêmes chiffres, et le détail de chaque ligne, sont consultables dans l'outil en ligne
avec la période « Janvier à {R["titre_mois"]} ».<br>Données fictives de démonstration. Conçu et réalisé par <b>Anée Marcel</b>, actuaire et data scientist.</div></section>''']

    # --- 01 Synthèse
    corps = f'''{bloc(f"Le mois de {nm}")}<div class="kpis k4">
{kpi(f"Primes émises en {nm}", m1(P["emises_m"]), "quittances échues dans le mois, TTC")}
{kpi(f"Primes encaissées", m1(P["enc_m"]), f"{p1(P['enc_m'] / P['emises_m'] * 100)} des primes émises du mois")}
{kpi(f"Commissions encaissées en {nm}", m1(C["credit_m"]), f"{C['avis_m']} paiements d'assureurs crédités en banque")}
{kpi("Nouveaux points à traiter", f"{len(nouveaux)}", m1(nouveaux.montant.sum()))}</div>
{bloc(f"Cumul de janvier à {nm} {an}")}<div class="kpis k4">
{kpi("Primes émises", m1(P["emises_y"]), f"dont {m1(P['enc_y'])} encaissées")}
{kpi("Commissions dues", m1(C["dues"]), "commissions échues de l'année")}
{kpi("Commissions reçues", m1(C["recues"]), f"{p1(C['taux'])} des commissions dues")}
{kpi("Commissions à régulariser", m1(C["ecart"]), "à demander aux assureurs", True)}</div>
<h2>Les messages du mois</h2><div class="message"><ol>
<li><b>Les assureurs ont payé {p1(C["taux"])} des commissions dues pour {an}.</b> Il reste {m1(C["ecart"])} à régulariser,
dont {m1(R["orig"].iloc[0])} de « {R["orig"].index[0].lower()} » (fiche 03).</li>
<li><b>{pire} présente l'écart le plus élevé : {p1(A.loc[pire, "ecart_pct"])} de ses commissions dues</b>, soit {m1(A.loc[pire, "ecart"])} (fiche 04).</li>
<li><b>{len(chq)} chèques clients, pour {m1(chq.montant.sum())}, sont enregistrés comme reçus mais n'apparaissent sur aucun bordereau de remise.</b>
Chacun est retracé jusqu'au client et au reçu (fiche 06).</li>
<li><b>{len(ren1)} contrats arrivent à échéance en {premier_mois}</b>, pour {m1(ren1.commission.sum())} de commissions annuelles ;
{int((ren1.sp >= 80).sum())} ont une sinistralité élevée (fiche 09).</li>
<li><b>La sinistralité de {sp_max} atteint {p1(sp_a.loc[sp_max, "sp"])}</b>, au-dessus du seuil d'attention de 80 % (fiche 08).</li></ol></div>
<h2>Décisions proposées</h2><div class="message"><ul>
<li>Envoyer à chaque assureur la liste détaillée de ses écarts (quittance, prime, taux, montant dû, montant reçu) et fixer une date de régularisation.</li>
<li>Faire vérifier par les responsables concernés les {len(chq)} chèques sans bordereau de remise, et relancer les {len(imp)} clients dont le chèque est revenu impayé.</li>
<li>Confier aux responsables commerciaux la liste des renouvellements de {premier_mois}, en commençant par les contrats à sinistralité élevée.</li>
<li>Préparer avec {sp_max} un dossier de sinistralité par branche.</li></ul></div>'''
    out.append(page("01", "Synthèse du mois", "Les chiffres clés du mois et de l'année, et les décisions qu'ils appellent.", corps, R))

    # --- 02 Primes
    t12, pb, pr, rt = R["t12"], R["par_branche"], R["par_resp"], R["retard"]
    corps = f'''{bloc(f"Le mois de {nm}")}<div class="kpis">
{kpi("Primes émises", m1(P["emises_m"]))}{kpi("Primes encaissées", m1(P["enc_m"]), p1(P["enc_m"] / P["emises_m"] * 100) + " des primes émises")}
{kpi("Reste à encaisser", m1(P["reste_m"]), "", True)}</div>
{bloc(f"Cumul de janvier à {nm} {an}")}<div class="kpis">
{kpi("Primes émises", m1(P["emises_y"]))}{kpi("Primes encaissées", m1(P["enc_y"]), p1(P["enc_y"] / P["emises_y"] * 100) + " des primes émises")}
{kpi("Reste à encaisser", m1(P["reste_y"]), "", True)}</div>
<h2>Primes émises et encaissées, mois par mois</h2>
<div class="graph">{barres_groupees([mc(m) for m in t12.index], [("Émises", t12.emises, NUIT2), ("Encaissées", t12.enc, ROUGE)], 7.4, 1.7, etiquettes=False)}</div>
<div class="grille"><div><h2>Par branche, {an}</h2>
{tab(["Branche", ">Émises", ">Encaissées", ">Reste", ">Taux"], [[b, ">" + m1(r.emises), ">" + m1(r.enc), ">" + m1(r.reste), ">" + p1(r.taux)] for b, r in pb.iterrows()],
     ["Total", ">" + m1(pb.emises.sum()), ">" + m1(pb.enc.sum()), ">" + m1(pb.reste.sum()), ">" + p1(pb.enc.sum() / pb.emises.sum() * 100)])}</div>
<div><h2>Par responsable de clientèle, {an}</h2>
{tab(["Responsable", ">Clients", ">Émises", ">Reste", ">Taux"], [[r_, ">" + str(int(r.clients)), ">" + m1(r.emises), ">" + m1(r.reste), ">" + p1(r.taux)] for r_, r in pr.iterrows()])}</div></div>
<div style="break-inside:avoid"><h2>Les primes non encaissées les plus importantes</h2>
{tab(["Client", "Responsable", "Contrat", "Assureur", "Échéance", ">Prime TTC"], [[r.id_client, r.responsable, r.num_police, r.assureur, d(r.date_echeance), ">" + n0(r.prime_ttc)] for r in rt.itertuples()])}
<p class="note">Échéances de plus de 30 jours sans encaissement. Sans paiement de la prime, la garantie n'est pas acquise (article 13 du Code CIMA) : le responsable du client doit le relancer.</p></div>'''
    out.append(page("02", "Primes émises et encaissées", "Ce que les clients devaient payer, ce qu'ils ont payé, et qui suit chaque client.", corps, R))

    # --- 03 Commissions
    tm, orig = R["tm"], R["orig"]
    tm_e = tm[tm.dues > 0]
    corps = f'''{bloc(f"Le mois de {nm}")}<div class="kpis">
{kpi("Avis de commission reçus", f"{C['avis_m']}", f"{C['avis_m_ok']} conformes (avis = fichier = banque)")}{kpi("Montant annoncé", m1(C["annonce_m"]))}
{kpi("Montant crédité en banque", m1(C["credit_m"]), "", C["credit_m"] < C["annonce_m"] - 100)}</div>
{bloc(f"Cumul de janvier à {nm} {an}")}<div class="kpis k4">
{kpi("Commissions dues", m1(C["dues"]))}{kpi("Commissions reçues", m1(C["recues"]), p1(C["taux"]) + " des commissions dues")}
{kpi("Écarts sur les quittances", m1(C["ecart_q"]))}{kpi("Commissions à régulariser", m1(C["ecart"]), f"dont {m1(C['ecart_p'])} sur les paiements", True)}</div>
<h2>Commissions dues et reçues, par mois d'encaissement de la prime</h2>
<div class="graph">{barres_groupees([mc(m) for m in tm_e.index], [("Dues", tm_e.dues, NUIT2), ("Reçues", tm_e.recues, ROUGE)], 7.4, 1.9, etiquettes=False)}</div>
<p class="note">Commission due : prime nette de la quittance × taux de la convention. Elle est échue 45 jours après la fin du mois où l'assureur a encaissé la prime ;
les mois les plus récents n'apparaissent donc pas encore.</p>
<h2>D'où viennent les {m1(C["ecart"])} à régulariser</h2>
<div class="graph">{barres_h(list(orig.index), list(orig / 1e6), [NUIT2] * len(orig), lambda v: f"{v:,.1f} M".replace(",", " ").replace(".", ","), 6.2, pas=0.28)}</div>
<p class="note">Contrôle de chaque paiement : l'avis reçu par e-mail est comparé au total du fichier Excel détaillé, le fichier au crédit bancaire d'ACS, et chaque ligne du fichier à la commission due sur la quittance.</p>'''
    out.append(page("03", "Commissions", "Ce que les assureurs doivent à ACS et ce qu'ils ont effectivement payé.", corps, R))

    # --- 04 Assureurs
    a_s = A.sort_values("ecart_pct", ascending=False)
    lig = [[f"<b>{a}</b>", ">" + m1(r.dues), ">" + m1(r.recues), (">" if a != pire else ">") + m1(r.ecart), ">" + p1(r.ecart_pct),
            ">" + p1(r.taux_conv), ">" + p1(r.taux_paye), ">" + str(r.non_recues), ">" + r.avis_ok] for a, r in A.iterrows()]
    tot = ["Total", ">" + m1(A.dues.sum()), ">" + m1(A.recues.sum()), ">" + m1(A.ecart.sum()), ">" + p1(A.ecart.sum() / A.dues.sum() * 100), "", "", ">" + str(A.non_recues.sum()), ""]
    commentaires = "".join(f"<li><b>{a}</b> : {m1(r.ecart)} à régulariser, soit {p1(r.ecart_pct)} des commissions dues ; {r.conformes:.0f} % des quittances sont conformes ; {r.non_recues} commission(s) non reçue(s) ; avis conformes : {r.avis_ok}.</li>" for a, r in a_s.iterrows())
    corps = f'''{bloc(f"Cumul de janvier à {nm} {an}, mêmes totaux que la fiche 03")}
{tab(["Assureur", ">Dues", ">Reçues", ">À régulariser", ">Écart", ">Taux convention", ">Taux payé", ">Non reçues", ">Avis conformes"], lig, tot)}
<p class="note">Taux payé : commissions reçues rapportées aux primes nettes des quittances payées. Non reçues : quittances échues sans aucune commission.</p>
<div class="grille"><div><h2>Commissions à régulariser</h2><div class="graph">{barres_h(list(a_s.index), list(a_s.ecart / 1e6), [ROUGE if a == pire else NUIT2 for a in a_s.index], lambda v: f"{v:,.1f} M".replace(",", " ").replace(".", ","), 3.4)}</div></div>
<div><h2>En % des commissions dues</h2><div class="graph">{barres_h(list(a_s.index), list(a_s.ecart_pct), [ROUGE if a == pire else NUIT2 for a in a_s.index], p1, 3.4)}</div></div></div>
<h2>Lecture par assureur</h2><div class="message"><ul>{commentaires}</ul></div>'''
    out.append(page("04", "Commissions par assureur", "Ce que chaque assureur doit, ce qu'il a payé et à quel taux.", corps, R))

    # --- 05 Points à traiter
    g = fpv.groupby("point").agg(n=("id", "size"), m=("montant", "sum"))
    g = g[g.m > 0].sort_values("m", ascending=False)
    cat = fpv.groupby("categorie").agg(n=("id", "size"), m=("montant", "sum"))
    trc = fpv.groupby("tranche", observed=False).agg(n=("id", "size"), m=("montant", "sum"))
    enc_set = set(enc_pts.point)
    expl = {"Contrats": "Contrats ou avenants émis par l'assureur et absents chez ACS, ou contrats sans aucune commission reçue",
            "Commissions": "Écarts constatés quittance par quittance", "Paiements": "Avis de commission non retrouvés en banque ou incomplets",
            "Encaissements": "Primes payées par les clients, à retracer jusqu'à la banque ou à l'assureur"}
    corps = f'''<div class="kpis k4">
{kpi("Points ouverts", f"{len(fpv)}", f"{m1(fpv.montant.sum())} en jeu")}{kpi(f"Nouveaux en {nm}", f"{len(nouveaux)}", m1(nouveaux.montant.sum()))}
{kpi("Commissions à régulariser", m1(com_pts.montant.sum()), "toutes années, fiches 03 et 07")}{kpi("Encaissements à retracer", m1(enc_pts.montant.sum()), f"{len(enc_pts)} quittances, fiche 06", True)}</div>
<h2>Montant par type de point</h2>
<div class="graph">{barres_h(list(g.index), list(g.m / 1e6), [ROUGE if p in enc_set else NUIT2 for p in g.index], lambda v: f"{v:,.1f} M".replace(",", " ").replace(".", ","), 5.6, pas=0.24)}</div>
<p class="note">Bleu : commissions à régulariser par les assureurs. Rouge : encaissements clients à retracer.</p>
<h2>Par catégorie</h2>
{tab(["Catégorie", "Ce que cela recouvre", ">Points", ">Montant"], [[c, expl.get(c, ""), ">" + str(int(r.n)), ">" + m1(r.m)] for c, r in cat.iterrows()])}
<h2>Depuis quand ces points sont ouverts</h2>
{tab(["Date de l'opération d'origine", ">Points", ">Montant"], [[t, ">" + str(int(r.n)), ">" + m1(r.m)] for t, r in trc.iterrows()])}
<p class="note">La date d'origine est celle de l'opération qui crée le point : échéance de la commission, réception du chèque, date du reçu ou de l'avis.
Les points anciens sont surtout des écarts que la reprise de l'historique fait apparaître : ils sont à traiter en premier.
Les {len(R["adm"])} points de suivi administratif (décharges à archiver, remises au-delà de 30 jours) ne portent pas de montant en jeu et sont suivis dans l'outil.</p>'''
    out.append(page("05", "Points à traiter", "Ce que les contrôles font ressortir, regroupé par nature.", corps, R))

    # --- 06 Encaissements à retracer
    def tab_trace(x, cheque=True):
        ent = ["Client", "Responsable", "Assureur", "Quittance", ">Montant", "Reçu", "Encaissé le", "Encaissé par"] + (["Chèque n°", "Banque"] if cheque else ["Moyen"]) + [">Depuis"]
        lg = [[r.client, r.responsable, r.assureur, r.quittance, ">" + n0(r.montant), r.recu, d(r.date_enc), r.encaisse_par]
              + ([r.cheque, r.banque] if cheque else [r.moyen]) + [f">{r.depuis:.0f} j"] for r in x.sort_values("montant", ascending=False).itertuples()]
        return tab(ent, lg, ["Total", "", "", "", ">" + n0(x.montant.sum()), "", "", ""] + (["", ""] if cheque else [""]) + [""], "petit")
    corps = f'''<p class="note" style="font-size:8.5pt">Chaque montant est retracé du reçu remis au client jusqu'à la banque et au bordereau de remise à l'assureur.
La dernière étape trouvée indique où chercher.</p>
<h2>Chèques reçus sans bordereau de remise à l'assureur ({len(chq)} · {m1(chq.montant.sum())})</h2>
{tab_trace(chq)}
<p class="note">Le chèque figure au registre et un reçu a été remis au client, mais aucun bordereau de remise ne le reprend. À vérifier : chèque encore au coffre, remis sans bordereau, ou bordereau non saisi.</p>
<h2>Chèques revenus impayés ({len(imp)} · {m1(imp.montant.sum())})</h2>
{tab_trace(imp)}
<p class="note">Le client n'a pas payé sa prime : la garantie n'est pas acquise tant qu'il n'a pas régularisé. Le responsable du client doit le relancer.</p>
<div style="break-inside:avoid"><h2>Espèces et mobile money à rapprocher avec la banque ({len(caisse)} · {m1(caisse.montant.sum())})</h2>
{tab_trace(caisse, cheque=False)}
<p class="note">Un reçu a été émis, mais aucun dépôt ou crédit correspondant n'apparaît sur le relevé bancaire. À vérifier avec la caisse ou le responsable qui a encaissé.</p></div>'''
    out.append(page("06", "Encaissements à retracer", "Les primes payées par les clients dont le parcours n'est pas complet, avec tous les éléments pour les retrouver.", corps, R))

    # --- 07 Commissions à régulariser : détail
    top = com_pts[com_pts.montant > 0].sort_values("montant", ascending=False).head(20)
    lt = [[f'<span style="white-space:nowrap">{r.id}</span>', r.point, f'<span style="white-space:nowrap">{r.assureur}</span>', r.reference, r.client or "", r.responsable or "",
           ">" + n0(r.montant), d(r.date), r.action] for r in top.itertuples()]
    corps = f'''<h2>Les {len(top)} écarts de commission les plus importants</h2>
{tab(["N°", "Point", "Assureur", "Référence", "Client", "Responsable", ">Montant", "Date d'origine", "Action proposée"], lt, classe="petit")}
<p class="note">Référence : numéro de quittance, de contrat ou d'avis de paiement. Date d'origine : date à laquelle la commission était due, ou date de l'avis.
La liste complète, avec le détail du calcul de chaque quittance, se trouve dans l'outil et peut être envoyée à l'assureur.</p>'''
    out.append(page("07", "Commissions à régulariser : le détail", "Les écarts au montant le plus élevé, à présenter à chaque assureur.", corps, R))

    # --- 08 Sinistralité
    sp_b = R["sp_b"]
    sa = sp_a.sort_values("sp", ascending=False)
    corps = f'''<div class="kpis k4">{kpi("Contrats non vie placés", f"{int(sp_a.contrats.sum())}")}{kpi("Primes acquises", m1(sp_a.primes.sum()))}
{kpi("Charge des sinistres", m1(sp_a.charge.sum()), f"{int(sp_a.nb.sum())} sinistres")}{kpi("S/P", p1(sp_a.charge.sum() / sp_a.primes.sum() * 100))}</div>
<div class="grille"><div><h2>S/P par assureur</h2><div class="graph">{barres_h(list(sa.index), list(sa.sp), [ROUGE if v >= 80 else NUIT2 for v in sa.sp], p1, 3.4)}</div></div>
<div><h2>S/P par branche</h2>{tab(["Branche", ">Contrats", ">Primes", ">Charge", ">S/P"], [[b, ">" + str(int(r.contrats)), ">" + m1(r.primes), ">" + m1(r.charge), ">" + p1(r.sp)] for b, r in sp_b.sort_values("sp", ascending=False).iterrows()])}</div></div>
<h2>Par assureur</h2>
{tab(["Assureur", ">Contrats", ">Primes acquises", ">Sinistres", ">Charge", ">S/P"], [[a, ">" + str(int(r.contrats)), ">" + m1(r.primes), ">" + str(int(r.nb)), ">" + m1(r.charge), ">" + p1(r.sp)] for a, r in sa.iterrows()],
     ["Total", ">" + str(int(sa.contrats.sum())), ">" + m1(sa.primes.sum()), ">" + str(int(sa.nb.sum())), ">" + m1(sa.charge.sum()), ">" + p1(sa.charge.sum() / sa.primes.sum() * 100)])}
<p class="note">Primes acquises : prime nette au prorata de la période couverte. Charge : montants payés et provisions des sinistres connus.
Les sinistres survenus mais pas encore déclarés seront estimés dans la version 2 : le S/P des derniers mois est provisoire.</p>'''
    out.append(page("08", "Sinistralité", "Ce que les contrats placés coûtent aux assureurs, par assureur et par branche.", corps, R))

    # --- 09 Renouvellements
    rm_ = R["ren_m"]
    lr = [[d(r.echeance), r.contrat, r.client, r.responsable, r.assureur, r.branche, ">" + n0(r.prime), ">" + n0(r.commission),
           ">" + (p1(r.sp) if pd.notna(r.sp) else ""), '<span class="rouge">Préparer le dossier S/P</span>' if r.sp >= 80 else ("Point annuel" if r.branche == "Vie et IFC" else "Appeler le client")] for r in ren1.itertuples()]
    corps = f'''{tab(["Mois", ">Contrats", ">Primes annuelles", ">Commissions annuelles", ">Contrats à S/P ≥ 80 %"], [[m.capitalize(), ">" + str(int(r.contrats)), ">" + m1(r.primes), ">" + m1(r.commissions), ">" + str(int(r.vigilance))] for m, r in rm_.iterrows()])}
<h2>Contrats à renouveler en {premier_mois} ({len(ren1)})</h2>
{tab(["Échéance", "Contrat", "Client", "Responsable", "Assureur", "Branche", ">Prime annuelle", ">Commission", ">S/P", "À faire"], lr, classe="petit")}
<p class="note">Liste à remettre aux responsables pour appeler chaque client avant l'échéance. Les listes des mois suivants figurent dans l'outil et dans les prochains rapports.</p>'''
    out.append(page("09", "Renouvellements à préparer", "Les échéances des trois prochains mois, et la liste des contrats du premier mois pour les commerciaux.", corps, R))

    return f'<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>ACS – Rapport mensuel de pilotage – {R["titre_mois"]}</title><style>{CSS}</style></head><body>{"".join(out)}</body></html>'


if __name__ == "__main__":
    import base64
    mois = sys.argv[1] if len(sys.argv) > 1 else "2026-11"
    R = construire(mois)
    logo = Path(__file__).parent / "acs-logo.png"
    h = html(R, base64.b64encode(logo.read_bytes()).decode() if logo.exists() else "")
    sortie = Path(__file__).parent / "rapports"
    sortie.mkdir(exist_ok=True)
    f_html = sortie / f"rapport_mensuel_{mois}.html"
    f_html.write_text(h, encoding="utf-8")
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch(); pg = b.new_page()
            pg.goto(f_html.resolve().as_uri()); pg.wait_for_timeout(500)
            pied = (f'<div style="width:100%;font-family:Inter,sans-serif;font-size:7px;color:#536174;padding:0 14mm;display:flex;justify-content:space-between;">'
                    f'<span>ACS · Rapport mensuel de pilotage · {R["titre_mois"]} · Données fictives de démonstration</span>'
                    f'<span>Conçu par Anée Marcel · page <span class="pageNumber"></span> sur <span class="totalPages"></span></span></div>')
            pg.pdf(path=str(sortie / f"rapport_mensuel_{mois}.pdf"), format="A4", print_background=True, prefer_css_page_size=True,
                   display_header_footer=True, header_template="<span></span>", footer_template=pied)
            b.close()
        print("PDF :", sortie / f"rapport_mensuel_{mois}.pdf")
    except ImportError:
        print("HTML :", f_html, "(installer playwright pour le PDF)")
