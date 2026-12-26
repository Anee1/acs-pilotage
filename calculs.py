"""Calculs de l'application : lecture des exports et rapprochements.

Toutes les données du dossier data/ sont fictives et servent à la démonstration.
"""
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).parent / "data"
ASOF = pd.Timestamp("2026-12-20")  # date d'arrêté de la démonstration

# Libellés neutres des points à vérifier, et actions associées
LIBELLES = {
    "Police absente du système d'ACS": ("Contrats", "Contrat émis par l'assureur, non enregistré chez ACS", "Enregistrer le contrat et demander les commissions"),
    "Avenant non transmis à ACS": ("Contrats", "Avenant émis par l'assureur, non reçu par ACS", "Demander l'avenant à l'assureur"),
    "Police codée sous un autre intermédiaire": ("Contrats", "Contrat sans aucune commission reçue (code intermédiaire à vérifier)", "Vérifier le code intermédiaire avec l'assureur"),
    "Commission non payée par l'assureur": ("Commissions", "Commission non reçue après échéance", "Demander le paiement à l'assureur"),
    "Taux appliqué inférieur à la convention": ("Commissions", "Taux appliqué inférieur à la convention", "Demander la régularisation du taux"),
    "Commission reprise sans annulation": ("Commissions", "Commission reprise sans annulation du contrat", "Demander le justificatif de la reprise"),
    "Commission annoncée mais absente des relevés d'ACS": ("Commissions", "Commission annoncée, crédit bancaire non retrouvé", "Vérifier le compte crédité avec l'assureur"),
    "Commission compensée avec des primes non reversées": ("Commissions", "Virement inférieur à l'avis (compensation à justifier)", "Demander le détail de la compensation"),
    "Fichier détaillé incomplet par rapport à l'avis": ("Commissions", "Détail Excel incomplet par rapport à l'avis", "Demander le fichier complet"),
    "Chèque revenu impayé": ("Encaissements", "Chèque client revenu impayé", "Relancer le client (garantie non acquise sans paiement)"),
    "Espèces encaissées non déposées en banque": ("Encaissements", "Versement en espèces à rapprocher avec la banque", "Rapprocher le reçu avec le dépôt bancaire"),
    "Paiement mobile money absent des relevés": ("Encaissements", "Paiement mobile money à rapprocher avec la banque", "Rapprocher le reçu avec le relevé"),
    "Chèque encaissé jamais remis à l'assureur": ("Encaissements", "Chèque client en attente de remise à l'assureur", "Vérifier la remise du chèque à l'assureur"),
    "Remise sans décharge signée": ("Suivi administratif", "Bordereau de remise sans décharge archivée", "Archiver la décharge de l'assureur"),
    "Reversement au-delà de 30 jours": ("Suivi administratif", "Reversement à l'assureur au-delà de 30 jours", "Accélérer les remises (délai réglementaire de 30 jours)"),
}


def _rd(nom, dates=()):
    return pd.read_csv(DATA / nom, parse_dates=list(dates))


def charger():
    """Lit les exports et calcule toutes les tables utilisées par l'application."""
    cl = _rd("clients.csv")
    conv = _rd("conventions.csv")
    pol = _rd("polices.csv", ["date_effet"])
    q = _rd("quittances.csv", ["date_echeance", "periode_debut", "periode_fin"])
    enc = _rd("encaissements.csv", ["date"])
    chq = _rd("registre_cheques.csv", ["date_reception"])
    bq = _rd("releves_bancaires.csv", ["date"])
    rem = _rd("bordereaux_remise.csv", ["date_remise"])
    reml = _rd("bordereaux_remise_lignes.csv")
    avis = _rd("avis_commissions.csv", ["date_email"])
    lig = _rd("fichiers_commissions.csv")
    emi = _rd("emissions_assureurs.csv", ["date_echeance", "date_enc_assureur"])
    sin = _rd("sinistres.csv", ["date_survenance", "date_declaration"])
    anom = _rd("points_a_verifier.csv")
    taux = {(r.assureur, r.branche): r.taux_pct for r in conv.itertuples()}

    cl["libelle"] = cl.id_client + " · " + cl.type + np.where(cl.secteur.notna(), " · " + cl.secteur.fillna(""), "")

    # ---------- Commissions, quittance par quittance ----------
    qa = q.merge(pol[["num_police", "id_client", "assureur", "branche", "mode_encaissement"]], on="num_police")
    qa = qa.merge(emi[["num_quittance", "date_enc_assureur"]], on="num_quittance", how="left")
    qa.loc[qa.type == "Ristourne", "date_enc_assureur"] = qa.date_echeance
    qa["origine"] = "Enregistrée chez ACS"
    # quittances émises par l'assureur et absentes chez ACS
    absent = emi[~emi.num_quittance.isin(set(q.num_quittance))].copy()
    absent["id_client"] = absent.num_police.map(pol.set_index("num_police").id_client)
    absent["origine"] = "Émise par l'assureur, absente chez ACS"
    qa = pd.concat([qa, absent], ignore_index=True)
    qa["taux_convention"] = [taux[(r.assureur, r.branche)] for r in qa.itertuples()]
    qa["commission_due"] = (qa.prime_nette * qa.taux_convention / 100).round()
    qa["exigible_le"] = qa.date_enc_assureur.dt.to_period("M").dt.end_time.dt.normalize() + pd.Timedelta(days=45)
    lq = lig.groupby("num_quittance").agg(
        commission_recue=("commission", "sum"), taux_applique=("taux_pct", "first"),
        reprises=("commission", lambda s: int((s < 0).sum())), avis=("num_avis", lambda s: ", ".join(sorted(set(s))))).reset_index()
    qa = qa.merge(lq, on="num_quittance", how="left")
    qa["commission_recue"] = qa.commission_recue.fillna(0)
    qa["ecart"] = qa.commission_due - qa.commission_recue

    def statut(r):
        if r.origine != "Enregistrée chez ACS":
            return "Absente chez ACS"
        if pd.isna(r.date_enc_assureur):
            return "Prime non encaissée"
        if r.exigible_le > ASOF:
            return "Pas encore échue"
        if r.type != "Ristourne" and r.reprises > 0:
            return "Reprise par l'assureur"
        if r.commission_recue == 0 and r.commission_due != 0:
            return "Non reçue"
        if pd.notna(r.taux_applique) and r.taux_applique < r.taux_convention - 0.01:
            return "Taux inférieur"
        if abs(r.ecart) <= max(100, abs(r.commission_due) * 0.005):
            return "Conforme"
        return "Écart de montant"

    qa["statut"] = [statut(r) for r in qa.itertuples()]
    qa["echue"] = qa.statut.isin(["Conforme", "Non reçue", "Taux inférieur", "Reprise par l'assureur", "Écart de montant", "Absente chez ACS"]) \
        & qa.date_enc_assureur.notna() & (qa.exigible_le <= ASOF)
    qa["mois"] = qa.date_enc_assureur.dt.to_period("M").astype(str)
    qa["annee"] = qa.date_enc_assureur.dt.year

    # ---------- Paiements des assureurs : avis, fichier, banque ----------
    tot = lig.groupby("num_avis").commission.sum()
    bc = bq[(bq.compte == "Commissions") & (bq.sens == "Crédit")].copy()
    bc["cle"] = bc.libelle.str.extract(r"(ASSUREUR [A-F] \d{4}-\d{2})")[0]
    credit = bc.groupby("cle").montant.sum()
    av = avis.copy()
    av["total_fichier"] = av.num_avis.map(tot).fillna(0)
    av["credit_bancaire"] = (av.assureur.str.upper() + " " + av.periode).map(credit).fillna(0)

    def st_avis(r):
        if r.credit_bancaire == 0:
            return "Crédit non retrouvé"
        if abs(r.total_fichier - r.montant_annonce) > 100:
            return "Détail incomplet"
        if r.montant_annonce - r.credit_bancaire > 100:
            return "Virement inférieur"
        return "Conforme"

    av["statut"] = [st_avis(r) for r in av.itertuples()]

    # ---------- Encaissements, quittance par quittance ----------
    be = bq[(bq.compte == "Encaissements") & (bq.sens == "Crédit")].copy()
    be["num_recu"] = be.libelle.str.extract(r"(R\d{6})")[0]
    depot = be.dropna(subset=["num_recu"]).groupby("num_recu").date.min()
    rl = reml.merge(rem[["num_bordereau", "date_remise", "decharge_signee"]], on="num_bordereau")
    rl = rl.sort_values("date_remise").drop_duplicates("num_quittance")
    eq = q.merge(pol[["num_police", "id_client", "assureur", "branche", "mode_encaissement"]], on="num_police")
    eq = eq.merge(emi[["num_quittance", "date_enc_assureur"]], on="num_quittance", how="left")
    e1 = enc.drop_duplicates("num_quittance").rename(columns={"date": "date_encaissement", "montant": "montant_encaisse", "moyen": "moyen"})
    eq = eq.merge(e1[["num_quittance", "num_recu", "date_encaissement", "montant_encaisse", "moyen"]], on="num_quittance", how="left")
    eq["date_depot_banque"] = eq.num_recu.map(depot)
    direct = eq.mode_encaissement == "Assureur"
    eq.loc[direct, "date_encaissement"] = eq.loc[direct, "date_enc_assureur"]
    eq.loc[direct & eq.date_enc_assureur.notna(), "moyen"] = "Payée à l'assureur"
    eq = eq.merge(rl[["num_quittance", "num_bordereau", "date_remise"]], on="num_quittance", how="left")
    chq_st = chq.drop_duplicates("num_quittance").set_index("num_quittance").statut
    eq["cheque"] = eq.num_quittance.map(chq_st)
    eq["delai_remise_j"] = (eq.date_remise - eq.date_encaissement).dt.days

    def st_enc(r):
        if r.mode_encaissement == "Assureur":
            return "Payée directement à l'assureur" if pd.notna(r.date_enc_assureur) else "Non encaissée"
        if pd.isna(r.date_encaissement):
            return "Non encaissée"
        if r.cheque == "Impayé":
            return "Chèque revenu impayé"
        if pd.notna(r.date_remise):
            return "Encaissée et remise à l'assureur"
        if r.moyen in ("Espèces", "Mobile money") and pd.isna(r.date_depot_banque):
            return "À rapprocher avec la banque"
        return "En attente de remise à l'assureur"

    eq["statut"] = [st_enc(r) for r in eq.itertuples()]
    eq["encaisse"] = np.where(eq.statut.isin(["Encaissée et remise à l'assureur", "En attente de remise à l'assureur",
                                              "À rapprocher avec la banque", "Payée directement à l'assureur"]), eq.prime_ttc, 0.0)
    eq["mois"] = eq.date_echeance.dt.to_period("M").astype(str)

    # ---------- Sinistralité : primes acquises au prorata et charge connue ----------
    nv = qa[(qa.branche != "Vie et IFC") & (qa.origine == "Enregistrée chez ACS")].copy()
    deb, fin = nv.periode_debut, nv.periode_fin
    duree = (fin - deb).dt.days + 1
    acq = ((fin.clip(upper=ASOF) - deb).dt.days + 1).clip(lower=0) / duree
    nv["prime_acquise"] = nv.prime_nette * acq.fillna(1)
    pa = nv.groupby("num_police").prime_acquise.sum()
    s = sin[sin.num_police.isin(set(pol.num_police))].copy()
    s["charge"] = s.montant_paye + s.provision
    ps = s.groupby("num_police").agg(nb_sinistres=("num_sinistre", "size"), payes=("montant_paye", "sum"),
                                     provisions=("provision", "sum"), charge=("charge", "sum"))
    sp = pol[pol.branche != "Vie et IFC"][["num_police", "id_client", "assureur", "branche", "date_effet", "prime_annuelle_nette"]].copy()
    sp = sp.join(pa, on="num_police").join(ps, on="num_police")
    sp[["prime_acquise", "nb_sinistres", "payes", "provisions", "charge"]] = sp[["prime_acquise", "nb_sinistres", "payes", "provisions", "charge"]].fillna(0)

    # ---------- Points à vérifier : commissions, à partir des mêmes rapprochements ----------
    e = qa[qa.echue & (qa.ecart > 100)].copy()
    pts = []
    def P(cat, point, montant, assureur, reference, date, detail, action):
        pts.append({"categorie": cat, "point": point, "montant": round(float(montant)), "assureur": assureur,
                    "reference": reference, "date": date, "detail": detail, "action": action})
    pp = e[e.statut == "Non reçue"].groupby("num_police").size()
    tot_q = qa[qa.echue & (qa.type != "Ristourne")].groupby("num_police").size()
    sans_com = [n for n in pp.index if pp[n] >= 2 and pp[n] == tot_q.get(n, 0)]
    for n, g in e[e.num_police.isin(sans_com)].groupby("num_police"):
        P("Contrats", "Contrat sans aucune commission reçue (code intermédiaire à vérifier)", g.ecart.sum(), g.assureur.iat[0], n,
          g.date_echeance.min(), f"{len(g)} quittances sans commission", "Vérifier le code intermédiaire avec l'assureur")
    ab = qa[qa.origine != "Enregistrée chez ACS"]
    for n, g in ab.groupby("num_police"):
        nouveau = n not in set(pol.num_police)
        P("Contrats", "Contrat émis par l'assureur, non enregistré chez ACS" if nouveau else "Avenant émis par l'assureur, non enregistré chez ACS",
          g[g.echue].ecart.clip(lower=0).sum(), g.assureur.iat[0], n, g.date_echeance.min(),
          f"{len(g)} quittance(s), prime nette {g.prime_nette.sum():,.0f} FCFA".replace(",", " "),
          "Enregistrer le contrat dans le système d'ACS" if nouveau else "Enregistrer l'avenant dans le système d'ACS")
    for r in e[(e.statut == "Non reçue") & ~e.num_police.isin(sans_com)].itertuples():
        P("Commissions", "Commission non reçue après échéance", r.ecart, r.assureur, r.num_quittance, r.exigible_le, r.num_police,
          "Demander le paiement à l'assureur")
    for (a, b), g in e[e.statut == "Taux inférieur"].groupby(["assureur", "branche"]):
        P("Commissions", "Taux appliqué inférieur à la convention", g.ecart.sum(), a, f"{b} ({len(g)} quittances)", g.date_echeance.min(),
          f"{g.taux_applique.min():.0f} % appliqués au lieu de {g.taux_convention.iat[0]:.0f} %", "Demander la régularisation du taux")
    for r in e[e.statut == "Reprise par l'assureur"].itertuples():
        P("Commissions", "Commission reprise sans annulation du contrat", r.ecart, r.assureur, r.num_quittance, r.exigible_le, r.num_police,
          "Demander le justificatif de la reprise")
    for r in e[e.statut == "Écart de montant"].itertuples():
        P("Commissions", "Montant reçu différent du montant dû", r.ecart, r.assureur, r.num_quittance, r.exigible_le, r.num_police,
          "Demander le détail du calcul")
    for r in av[av.statut != "Conforme"].itertuples():
        if r.statut == "Crédit non retrouvé":
            P("Paiements", "Commission annoncée, crédit bancaire non retrouvé", r.montant_annonce, r.assureur, r.num_avis, r.date_email,
              f"Période {r.periode}", "Vérifier le compte crédité avec l'assureur")
        elif r.statut == "Virement inférieur":
            P("Paiements", "Virement inférieur à l'avis (compensation à justifier)", r.montant_annonce - r.credit_bancaire, r.assureur, r.num_avis,
              r.date_email, f"Période {r.periode}", "Demander le détail de la compensation")
        else:
            P("Paiements", "Détail Excel incomplet par rapport à l'avis", r.montant_annonce - r.total_fichier, r.assureur, r.num_avis, r.date_email,
              f"Période {r.periode}", "Demander le fichier complet")

    # ---------- Points à vérifier : encaissements et suivi administratif (moteur de contrôle) ----------
    pv = anom[anom.famille.isin(["Encaissements", "Reversements"])].copy()
    pv["categorie"] = pv.type.map(lambda t: LIBELLES.get(t, ("Encaissements", t, ""))[0])
    pv["point"] = pv.type.map(lambda t: LIBELLES.get(t, ("", t, ""))[1])
    pv["action"] = pv.type.map(lambda t: LIBELLES.get(t, ("", "", ""))[2])
    pv["reference"] = pv.num_quittance.fillna(pv.num_bordereau).fillna(pv.num_cheque.astype("string"))
    pv["detail"] = np.where(pv.categorie == "Suivi administratif", pv.detail.fillna(""), "")
    pv = pd.concat([pd.DataFrame(pts), pv[["categorie", "point", "montant", "assureur", "reference", "date", "detail", "action"]]], ignore_index=True)
    pv["date"] = pd.to_datetime(pv.date)
    ordre = {"Contrats": 0, "Commissions": 1, "Paiements": 2, "Encaissements": 3, "Suivi administratif": 4}
    pv = pv.sort_values(["categorie", "montant"], key=lambda c: c.map(ordre) if c.name == "categorie" else -c).reset_index(drop=True)
    pv.insert(0, "id", [f"PV-{i + 1:03d}" for i in range(len(pv))])

    return {"clients": cl, "polices": pol, "commissions": qa, "avis": av, "encaissements": eq,
            "sinistres": s, "sinistralite": sp, "points": pv, "conventions": conv}
