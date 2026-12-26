"""ACS : pilotage et contrôle des commissions. Démonstration de la version 1.

Conçue et réalisée par Anée Marcel, actuaire et data scientist.
Toutes les données sont fictives.
"""
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import calculs
import rapport_mensuel

MOIS_RAPPORT = "2026-11"  # mois du dernier rapport mensuel envoyé à la direction

st.set_page_config(page_title="ACS · Pilotage des commissions", page_icon="📊", layout="wide")

NUIT, NUIT2, ROUGE, BLEU, SABLE, GRIS, FILET = "#0B1F35", "#163B65", "#D8123C", "#3B82C4", "#B89A60", "#536174", "#E2E8F0"
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]

st.markdown(f"""
<style>
h1, h2, h3 {{ color: {NUIT}; letter-spacing: -0.01em; }}
[data-testid="stMetric"] {{ background: #FFFFFF; border: 1px solid {FILET}; border-radius: 6px; padding: 14px 16px; }}
[data-testid="stMetricLabel"] p {{ color: {GRIS}; font-size: 0.85rem; }}
[data-testid="stMetricValue"] {{ color: {NUIT}; font-size: 1.6rem; }}
.acs-bandeau {{ background: {NUIT}; border-top: 4px solid {ROUGE}; border-radius: 6px; padding: 18px 24px; margin-bottom: 18px; }}
.acs-bandeau p {{ margin: 0; color: #C3CEDB; font-size: 0.9rem; }}
.acs-bandeau h1 {{ margin: 4px 0 6px; color: #FFFFFF; font-size: 1.7rem; padding: 0; }}
.acs-sur {{ color: #FF8FA3 !important; font-size: 0.75rem !important; letter-spacing: .12em; text-transform: uppercase; font-weight: 600; }}
.acs-note {{ color: {GRIS}; font-size: 0.85rem; }}
.acs-pied {{ color: {GRIS}; font-size: 0.8rem; border-top: 1px solid {FILET}; padding-top: 10px; margin-top: 28px; }}
</style>""", unsafe_allow_html=True)


# ---------- Mise en forme ----------
def fcfa(v):
    return "—" if pd.isna(v) else f"{v:,.0f}".replace(",", " ") + " FCFA"


def millions(v):
    return "—" if pd.isna(v) else f"{v / 1e6:,.1f}".replace(",", " ").replace(".", ",") + " M"


def pct(v):
    return "—" if pd.isna(v) else f"{v:.1f}".replace(".", ",") + " %"


def mois_lib(m):
    a, mo = str(m).split("-")
    return f"{MOIS[int(mo) - 1]} {a[2:]}"


def lib(a):
    return str(a).replace("Assureur ", "Assureur<br>")


def bandeau(titre, texte):
    st.markdown(f'<div class="acs-bandeau"><p class="acs-sur">ACS · Démonstration de la version 1</p><h1>{titre}</h1><p>{texte}</p></div>',
                unsafe_allow_html=True)


def pied():
    st.markdown('<p class="acs-pied">Conçu et réalisé par <b>Anée Marcel</b>, actuaire et data scientist. '
                'Données fictives générées pour la démonstration : 300 clients, 6 assureurs (A à F), janvier 2025 à décembre 2026.</p>',
                unsafe_allow_html=True)


def mise_en_page(fig, hauteur=360, legende=True):
    fig.update_layout(height=hauteur, margin=dict(l=10, r=10, t=30, b=10), plot_bgcolor="white", paper_bgcolor="white",
                      font=dict(family="Inter, sans-serif", size=13, color=NUIT), bargap=0.25, bargroupgap=0.08,
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title=None) if legende else None, showlegend=legende,
                      separators=", ", hoverlabel=dict(bgcolor="white"))
    fig.update_yaxes(gridcolor="#EDF1F6", zeroline=True, zerolinecolor="#C3CEDB")
    fig.update_xaxes(showgrid=False)
    return fig


def barres_groupees(cats, series, hauteur=360, unite_m=True, etiquettes=None):
    if etiquettes is None:
        etiquettes = len(cats) <= 8
    fig = go.Figure()
    for nom, valeurs, couleur in series:
        txt = [millions(v) if unite_m else pct(v) for v in valeurs]
        fig.add_bar(name=nom, x=cats, y=[v / 1e6 for v in valeurs] if unite_m else list(valeurs), marker_color=couleur,
                    text=txt if etiquettes else None, textposition="inside", textangle=-90, insidetextanchor="end",
                    textfont=dict(size=11, color="white"), customdata=txt, hovertemplate="%{x}<br>" + nom + " : %{customdata}<extra></extra>")
    fig.update_layout(barmode="group")
    fig.update_yaxes(title="Millions de FCFA" if unite_m else None)
    return mise_en_page(fig, hauteur)


def anneau(labels, valeurs, couleurs, centre, sous_centre="", hauteur=320):
    fig = go.Figure(go.Pie(labels=labels, values=valeurs, hole=0.6, marker=dict(colors=couleurs, line=dict(color="white", width=2)),
                           sort=False, direction="clockwise", texttemplate="%{percent:.1%}", textfont=dict(size=13, color="white"),
                           customdata=[millions(v) for v in valeurs], hovertemplate="%{label}<br>%{customdata} (%{percent})<extra></extra>"))
    fig.update_layout(height=hauteur, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="white", font=dict(family="Inter, sans-serif", color=NUIT),
                      legend=dict(orientation="v", yanchor="middle", y=0.5, x=1.02), separators=", ",
                      annotations=[dict(text=f"<b>{centre}</b><br><span style='font-size:12px;color:{GRIS}'>{sous_centre}</span>", showarrow=False,
                                        font=dict(size=20, color=NUIT), x=0.5, y=0.5, xref="paper", yref="paper", xanchor="center")])
    return fig


def bloc_primes(x, titre):
    """Indicateurs et anneaux des primes émises / encaissées / non encaissées."""
    em, enc = x.prime_ttc.sum(), x.encaisse.sum()
    reste = em - enc
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Primes émises", millions(em), help="Quittances dont l'échéance tombe dans la période, TTC.")
    c2.metric("Primes encaissées", millions(enc), help="Encaissées par ACS ou directement par l'assureur.")
    c3.metric("Reste à encaisser", millions(reste))
    c4.metric("Taux d'encaissement", pct(enc / em * 100 if em else None))
    nr = x[x.encaisse == 0].groupby("branche").prime_ttc.sum().sort_values(ascending=False)
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**{titre} : encaissées et non encaissées**")
        st.plotly_chart(anneau(["Encaissées", "Non encaissées"], [enc, reste], [NUIT2, ROUGE], pct(enc / em * 100 if em else 0), "encaissées"), use_container_width=True)
    with col2:
        st.markdown("**Primes non encaissées, par branche**")
        pal = [ROUGE, NUIT2, SABLE, BLEU, "#AD0C2E", "#8FA3B8", "#536174"]
        if len(nr):
            st.plotly_chart(anneau(nr.index.tolist(), nr.values.tolist(), pal[:len(nr)], millions(nr.sum()), "non encaissées"), use_container_width=True)
        else:
            st.info("Toutes les primes de la période sont encaissées.")


def tableau(df, formats=None, hauteur=None, cle=None, selection=False):
    df = df.copy()
    for col in df.columns:
        if pd.api.types.is_string_dtype(df[col]) or df[col].dtype == object:
            df[col] = df[col].astype(object).where(df[col].notna(), "")
    for col, f in (formats or {}).items():
        if f == "fcfa" and col in df:
            df[col] = df[col].round(0)
        elif f == "pct" and col in df:
            df[col] = df[col].map(lambda v: "" if pd.isna(v) else f"{v:.1f} %".replace(".", ","))
        elif f == "date" and col in df:
            d = pd.to_datetime(df[col], errors="coerce")
            df[col] = d.dt.strftime("%d/%m/%Y").where(d.notna(), "")
    cfg = {}
    for col, f in (formats or {}).items():
        if f == "fcfa":
            cfg[col] = st.column_config.NumberColumn(col, format="localized")
    kw = dict(hide_index=True, use_container_width=True, column_config=cfg, key=cle)
    if hauteur:
        kw["height"] = hauteur
    if selection:
        kw.update(on_select="rerun", selection_mode="single-row")
    return st.dataframe(df, **kw)


@st.cache_data
def donnees():
    return calculs.charger()


@st.cache_data
def rapport():
    return rapport_mensuel.construire(MOIS_RAPPORT)


D = donnees()
R = rapport()
QA, AV, EQ, SP, SIN, PV, CL, POL = (D[k] for k in ["commissions", "avis", "encaissements", "sinistralite", "sinistres", "points", "clients", "polices"])
ASSUREURS = sorted(QA.assureur.unique())

# ---------- Barre latérale ----------
logo = Path(__file__).parent / "acs-logo.png"
if logo.exists():
    st.sidebar.image(str(logo), width=150)
FIN_RAPPORT = pd.Period(MOIS_RAPPORT, "M").end_time.normalize()
LIB_RAPPORT = f"Janvier à {R['titre_mois']} (rapport de {R['nom_mois']})"
PERIODES = {LIB_RAPPORT: (2026, pd.Timestamp(2026, 1, 1), FIN_RAPPORT), "Année 2025": (2025, pd.Timestamp(2025, 1, 1), pd.Timestamp(2025, 12, 31)),
            "Toute la période": (None, None, None)}
periode = st.sidebar.selectbox("Période", list(PERIODES), index=0,
                               help="Par défaut, la même période que le dernier rapport mensuel : les chiffres sont identiques à ceux du PDF.")
annee, DEB, FIN = PERIODES[periode]
EST_RAPPORT = periode == LIB_RAPPORT
st.sidebar.caption("Commissions : commissions échues dont la prime a été encaissée par l'assureur sur la période. "
                   "Primes : quittances dont l'échéance tombe dans la période. Arrêté au 20 décembre 2026. Données fictives.")


def filtre_annee(df, col="annee"):
    return df if annee is None else df[df[col] == annee]


def filtre_primes(df):
    return df if DEB is None else df[(df.date_echeance >= DEB) & (df.date_echeance <= FIN)]


RESP = CL.set_index("id_client").producteur


def renvoi(fiche):
    if EST_RAPPORT:
        st.caption(f"Mêmes chiffres que la fiche {fiche} du rapport mensuel de {R['titre_mois']}.")


# =====================================================================
def page_synthese():
    bandeau("Pilotage des commissions", "Ce que les assureurs doivent à ACS, ce qu'ils ont payé, et où se trouvent les écarts.")
    if EST_RAPPORT:
        P, C = R["primes"], R["com"]
        st.markdown(f"**Le mois de {R['nom_mois']}**")
        m1_, m2_, m3_, m4_, m5_ = st.columns(5)
        m1_.metric(f"Primes émises en {R['nom_mois']}", millions(P["emises_m"]))
        m2_.metric("Primes encaissées", millions(P["enc_m"]), help=f"{pct(P['enc_m'] / P['emises_m'] * 100)} des primes émises du mois")
        m3_.metric("Reste à encaisser", millions(P["reste_m"]), help="Primes émises du mois non encore encaissées.")
        m4_.metric(f"Commissions encaissées", millions(C["credit_m"]), help="Paiements d'assureurs crédités sur le compte bancaire dans le mois.")
        m5_.metric("Nouveaux points à traiter", f"{len(R['nouveaux'])}")
    st.markdown(f"**Primes · {periode.split(' (')[0]}**")
    bloc_primes(filtre_primes(EQ), "Primes de la période")
    st.markdown(f"**Commissions · {periode.split(' (')[0]}**")
    e = filtre_annee(QA[QA.echue])
    a = AV if annee is None else AV[AV.periode.str.startswith(str(annee))]
    a = a.assign(manque=lambda d: d.montant_annonce.where(d.statut == "Crédit non retrouvé",
                                                          (d.montant_annonce - d.credit_bancaire).where(d.statut == "Virement inférieur",
                                                                                                       (d.montant_annonce - d.total_fichier).where(d.statut == "Détail incomplet", 0))))
    dues, recues = e.commission_due.sum(), e.commission_recue.sum()
    ecart = e.ecart.clip(lower=0).sum() + a.manque.sum()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Commissions dues", millions(dues), help="Prime nette encaissée par l'assureur × taux de la convention, pour les commissions échues.")
    c2.metric("Commissions reçues", millions(recues), help="Total des lignes des fichiers détaillés transmis par les assureurs.")
    c3.metric("Écart à régulariser", millions(ecart), help="Écarts quittance par quittance, plus les paiements annoncés et non retrouvés en banque.")
    c4.metric("Taux de recouvrement", pct(recues / dues * 100 if dues else None))
    st.markdown('<p class="acs-note">Une commission est échue 45 jours après la fin du mois où l\'assureur a encaissé la prime. '
                'Les commissions pas encore échues ne sont pas comptées comme des écarts.</p>', unsafe_allow_html=True)

    g = e.groupby("assureur").agg(dues=("commission_due", "sum"), recues=("commission_recue", "sum"),
                                  ecart=("ecart", lambda s: s.clip(lower=0).sum())).reindex(ASSUREURS).fillna(0)
    g["ecart"] = g.ecart + a.groupby("assureur").manque.sum().reindex(ASSUREURS).fillna(0)
    g["ecart_pct"] = g.ecart / g.dues * 100
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Commissions dues et reçues, par assureur")
        st.plotly_chart(barres_groupees([lib(i) for i in g.index], [("Dues", g.dues, NUIT2), ("Reçues", g.recues, ROUGE)], 380), use_container_width=True)
    with col2:
        st.subheader("Écart à régulariser, par assureur")
        gs = g.sort_values("ecart", ascending=False)
        fig = go.Figure(go.Bar(x=[lib(i) for i in gs.index], y=gs.ecart / 1e6, marker_color=SABLE,
                               text=[f"{millions(v)}<br>({pct(p)})" for v, p in zip(gs.ecart, gs.ecart_pct)], textfont=dict(size=12),
                               textposition="outside", cliponaxis=False, constraintext="none", hovertemplate="%{x}<br>%{text}<extra></extra>"))
        fig.update_yaxes(title="Millions de FCFA")
        st.plotly_chart(mise_en_page(fig, 380, legende=False), use_container_width=True)

    st.subheader("D'où viennent les écarts")
    noms = {"Non reçue": "Commission non reçue après échéance", "Taux inférieur": "Taux inférieur à la convention",
            "Reprise par l'assureur": "Reprise sans annulation du contrat", "Écart de montant": "Montant reçu différent du montant dû"}
    origine = e[e.statut.isin(list(noms))].groupby("statut").ecart.apply(lambda s: s.clip(lower=0).sum()).rename(index=noms)
    origine = pd.concat([origine, a[a.manque > 0].groupby("statut").manque.sum().rename(index={
        "Crédit non retrouvé": "Paiement annoncé, non retrouvé en banque", "Virement inférieur": "Virement inférieur à l'avis",
        "Détail incomplet": "Détail Excel incomplet"})])
    origine = origine[origine > 0].sort_values()
    fig = go.Figure(go.Bar(y=origine.index, x=origine / 1e6, orientation="h", marker_color=NUIT2,
                           text=[millions(v) for v in origine], textposition="outside", cliponaxis=False,
                           hovertemplate="%{y} : %{text}<extra></extra>"))
    fig.update_xaxes(title="Millions de FCFA")
    st.plotly_chart(mise_en_page(fig, 300, legende=False), use_container_width=True)

    st.subheader("Tableau par assureur")
    pay = e[e.commission_recue > 0]
    ta = g[["dues", "recues", "ecart", "ecart_pct"]].copy()
    ta["taux_conv"] = pay.groupby("assureur").commission_due.sum() / pay.groupby("assureur").prime_nette.sum() * 100
    ta["taux_paye"] = pay.groupby("assureur").commission_recue.sum() / pay.groupby("assureur").prime_nette.sum() * 100
    ta["non_recues"] = e[e.statut == "Non reçue"].groupby("assureur").size().reindex(ta.index).fillna(0).astype(int)
    ta["avis"] = a.groupby("assureur").statut.apply(lambda s: f"{(s == 'Conforme').sum()} sur {len(s)}").reindex(ta.index)
    ta = ta.reset_index().rename(columns={"assureur": "Assureur", "dues": "Dues", "recues": "Reçues", "ecart": "À régulariser", "ecart_pct": "Écart",
                                          "taux_conv": "Taux convention", "taux_paye": "Taux payé", "non_recues": "Non reçues", "avis": "Avis conformes"})
    tableau(ta, {"Dues": "fcfa", "Reçues": "fcfa", "À régulariser": "fcfa", "Écart": "pct", "Taux convention": "pct", "Taux payé": "pct"})
    renvoi("01, 03 et 04")

    c1, c2, c3 = st.columns(3)
    c1.metric("Avis de commission reçus", f"{len(a)}")
    c2.metric("Avis conformes (avis = fichier = banque)", f"{(a.statut == 'Conforme').sum()}")
    c3.metric("Avis à vérifier", f"{(a.statut != 'Conforme').sum()}")
    pied()


# =====================================================================
def page_assureur():
    bandeau("Commissions par assureur", "Du paiement global jusqu'à chaque contrat et chaque quittance.")
    ass = st.selectbox("Assureur", ASSUREURS)
    x = filtre_annee(QA[QA.assureur == ass])
    e = x[x.echue]
    dues, recues = e.commission_due.sum(), e.commission_recue.sum()
    st.markdown(f"**Primes placées chez {ass}**")
    bloc_primes(filtre_primes(EQ[EQ.assureur == ass]), f"Primes {ass}")
    st.markdown(f"**Commissions dues par {ass}**")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Commissions dues", millions(dues))
    c2.metric("Commissions reçues", millions(recues))
    av_a = AV[AV.assureur == ass] if annee is None else AV[(AV.assureur == ass) & AV.periode.str.startswith(str(annee))]
    manque = (av_a.montant_annonce.where(av_a.statut == "Crédit non retrouvé", 0) + (av_a.montant_annonce - av_a.credit_bancaire).where(av_a.statut == "Virement inférieur", 0)
              + (av_a.montant_annonce - av_a.total_fichier).where(av_a.statut == "Détail incomplet", 0)).sum()
    c3.metric("Écart à régulariser", millions(e.ecart.clip(lower=0).sum() + manque),
              help="Écarts quittance par quittance, plus les paiements annoncés et non retrouvés en banque.")
    c4.metric("Quittances conformes", pct((e.statut == "Conforme").mean() * 100 if len(e) else None))

    m = e.groupby("mois").agg(dues=("commission_due", "sum"), recues=("commission_recue", "sum")).sort_index()
    st.subheader("Commissions dues et reçues, par mois d'encaissement de la prime")
    st.plotly_chart(barres_groupees([mois_lib(i) for i in m.index], [("Dues", m.dues, NUIT2), ("Reçues", m.recues, ROUGE)], 340),
                    use_container_width=True)

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Écart par branche")
        b = e.groupby("branche").agg(dues=("commission_due", "sum"), ecart=("ecart", lambda s: s.clip(lower=0).sum())).sort_values("ecart", ascending=False)
        fig = go.Figure(go.Bar(x=b.index, y=b.ecart / 1e6, marker_color=SABLE, text=[millions(v) for v in b.ecart],
                               textposition="outside", cliponaxis=False, hovertemplate="%{x} : %{text}<extra></extra>"))
        fig.update_yaxes(title="Millions de FCFA")
        st.plotly_chart(mise_en_page(fig, 300, legende=False), use_container_width=True)
    with col2:
        st.subheader("Taux de la convention et taux payé")
        t = e[e.commission_recue > 0].groupby("branche").agg(conv=("taux_convention", "first"), base=("prime_nette", "sum"), recu=("commission_recue", "sum"))
        t["paye"] = t.recu / t.base * 100
        st.plotly_chart(barres_groupees(t.index.tolist(), [("Convention", t.conv.tolist(), NUIT2), ("Payé", t.paye.round(1).tolist(), ROUGE)], 300,
                                        unite_m=False).update_yaxes(title="%"), use_container_width=True)

    st.subheader("Paiements reçus : avis, fichier détaillé et banque")
    st.caption("Chaque avis reçu par e-mail est comparé au total du fichier Excel détaillé, puis au crédit sur le compte bancaire d'ACS.")
    a = av_a
    ta = a[["num_avis", "periode", "date_email", "montant_annonce", "total_fichier", "credit_bancaire", "statut"]].rename(columns={
        "num_avis": "Avis", "periode": "Période", "date_email": "Reçu le", "montant_annonce": "Montant annoncé",
        "total_fichier": "Total du fichier", "credit_bancaire": "Crédit bancaire", "statut": "Contrôle"})
    tableau(ta.sort_values("Période", ascending=False), {"Montant annoncé": "fcfa", "Total du fichier": "fcfa", "Crédit bancaire": "fcfa", "Reçu le": "date"}, 260)

    st.subheader("Détail par contrat")
    statuts = ["Conforme", "Non reçue", "Taux inférieur", "Écart de montant", "Reprise par l'assureur", "Absente chez ACS", "Pas encore échue", "Prime non encaissée"]
    choix = st.multiselect("Statut des quittances", statuts, default=[s for s in statuts if s not in ("Conforme", "Pas encore échue", "Prime non encaissée")],
                           help="Par défaut, seules les quittances en écart sont affichées.")
    y = x[x.statut.isin(choix)]
    pc = y.groupby("num_police").agg(client=("id_client", "first"), branche=("branche", "first"), quittances=("num_quittance", "size"),
                                     prime=("prime_nette", "sum"), due=("commission_due", "sum"), recue=("commission_recue", "sum"),
                                     ecart=("ecart", "sum"), statut=("statut", lambda s: ", ".join(sorted(set(s))))).reset_index()
    pc = pc.sort_values("ecart", ascending=False).rename(columns={
        "num_police": "Contrat", "client": "Client", "branche": "Branche", "quittances": "Quittances", "prime": "Prime nette",
        "due": "Commission due", "recue": "Commission reçue", "ecart": "Écart", "statut": "Statut"})
    st.caption(f"{len(pc)} contrat(s). Cliquez sur une ligne pour voir ses quittances.")
    sel = tableau(pc, {"Prime nette": "fcfa", "Commission due": "fcfa", "Commission reçue": "fcfa", "Écart": "fcfa"}, 320, cle=f"pc_{ass}", selection=True)
    lignes = sel.selection.rows if sel and hasattr(sel, "selection") else []
    if lignes:
        pol = pc.iloc[lignes[0]]["Contrat"]
        d = x[x.num_police == pol].sort_values("date_echeance")
        st.markdown(f"**Quittances du contrat {pol}**")
        td = d[["num_quittance", "type", "date_echeance", "prime_nette", "taux_convention", "commission_due", "taux_applique",
                "commission_recue", "ecart", "avis", "statut"]].rename(columns={
            "num_quittance": "Quittance", "type": "Type", "date_echeance": "Échéance", "prime_nette": "Prime nette",
            "taux_convention": "Taux convention", "commission_due": "Commission due", "taux_applique": "Taux appliqué",
            "commission_recue": "Commission reçue", "ecart": "Écart", "avis": "Avis de paiement", "statut": "Statut"})
        tableau(td, {"Prime nette": "fcfa", "Commission due": "fcfa", "Commission reçue": "fcfa", "Écart": "fcfa",
                     "Taux convention": "pct", "Taux appliqué": "pct", "Échéance": "date"})

    rec = x[x.echue & (x.ecart > 0)][["num_police", "num_quittance", "id_client", "branche", "date_echeance", "prime_nette", "taux_convention",
                                       "commission_due", "commission_recue", "ecart", "statut"]]
    st.download_button(f"Télécharger la liste des écarts à régulariser avec {ass} (CSV)", rec.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                       file_name=f"ecarts_commissions_{ass.replace(' ', '_')}.csv", mime="text/csv")
    pied()


# =====================================================================
def page_clients():
    bandeau("Encaissements par client", "Primes émises, encaissées et remises aux assureurs, client par client.")
    x = filtre_primes(EQ).assign(responsable=lambda d: d.id_client.map(RESP))
    pc = x.groupby("id_client").agg(contrats=("num_police", "nunique"), emises=("prime_ttc", "sum"), encaissees=("encaisse", "sum"),
                                    attente=("statut", lambda s: (s.isin(["En attente de remise à l'assureur", "À rapprocher avec la banque", "Chèque revenu impayé"])).sum()))
    pc["reste"] = pc.emises - pc.encaissees
    pc["taux"] = pc.encaissees / pc.emises * 100
    pc = pc.join(CL.set_index("id_client")[["type", "secteur", "producteur"]]).sort_values("encaissees", ascending=False)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Primes émises (TTC)", millions(pc.emises.sum()))
    c2.metric("Primes encaissées", millions(pc.encaissees.sum()))
    c3.metric("Reste à encaisser", millions(pc.reste.sum()))
    c4.metric("Quittances à suivre", f"{int(pc.attente.sum())}", help="En attente de remise, à rapprocher avec la banque, ou chèque revenu impayé.")

    renvoi("02")
    def resume(par):
        t = x.groupby(par).agg(emises=("prime_ttc", "sum"), enc=("encaisse", "sum"))
        t["reste"] = t.emises - t.enc
        t["taux"] = t.enc / t.emises * 100
        return t.sort_values("emises", ascending=False).reset_index().rename(columns={
            par: par.capitalize(), "emises": "Primes émises", "enc": "Primes encaissées", "reste": "Reste à encaisser", "taux": "Taux d'encaissement"})
    fm = {"Primes émises": "fcfa", "Primes encaissées": "fcfa", "Reste à encaisser": "fcfa", "Taux d'encaissement": "pct"}
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Par branche")
        tableau(resume("branche"), fm)
    with col2:
        st.subheader("Par responsable de clientèle")
        tableau(resume("responsable"), fm)

    st.subheader("Les 15 premiers clients par primes encaissées")
    t15 = pc.head(15)
    st.plotly_chart(barres_groupees(t15.index.tolist(), [("Émises", t15.emises, NUIT2), ("Encaissées", t15.encaissees, ROUGE)], 360),
                    use_container_width=True)

    st.subheader("Tous les clients")
    tc = pc.reset_index()[["id_client", "producteur", "type", "secteur", "contrats", "emises", "encaissees", "reste", "taux", "attente"]].rename(columns={
        "id_client": "Client", "producteur": "Responsable", "type": "Type", "secteur": "Secteur", "contrats": "Contrats", "emises": "Primes émises",
        "encaissees": "Primes encaissées", "reste": "Reste à encaisser", "taux": "Taux d'encaissement", "attente": "Quittances à suivre"})
    st.caption("Cliquez sur une ligne pour ouvrir la fiche du client.")
    sel = tableau(tc, {"Primes émises": "fcfa", "Primes encaissées": "fcfa", "Reste à encaisser": "fcfa", "Taux d'encaissement": "pct"}, 320,
                  cle="clients", selection=True)
    lignes = sel.selection.rows if sel and hasattr(sel, "selection") else []
    cli = tc.iloc[lignes[0]]["Client"] if lignes else tc.iloc[0]["Client"]

    info = CL.set_index("id_client").loc[cli]
    st.subheader(f"Fiche client {cli}")
    st.markdown(f"Responsable : **{info.producteur}** · {info.type}" + (f" · {info.secteur}" if pd.notna(info.secteur) else "") + f" · {info.commune} · client depuis {str(info.entree_relation)[:4]}"
                + (" · dossier KYC complet" if info.kyc_complet else " · **dossier KYC incomplet**"))
    p = POL[POL.id_client == cli][["num_police", "assureur", "branche", "date_effet", "prime_annuelle_nette", "fractionnement", "mode_encaissement"]].rename(columns={
        "num_police": "Contrat", "assureur": "Assureur", "branche": "Branche", "date_effet": "Effet", "prime_annuelle_nette": "Prime annuelle nette",
        "fractionnement": "Fractionnement", "mode_encaissement": "Encaissé par"})
    tableau(p, {"Prime annuelle nette": "fcfa", "Effet": "date"})
    d = x[x.id_client == cli].sort_values("date_echeance")
    tq = d[["num_quittance", "num_police", "date_echeance", "prime_ttc", "date_encaissement", "moyen", "num_recu", "date_depot_banque",
            "num_bordereau", "date_remise", "delai_remise_j", "statut"]].rename(columns={
        "num_quittance": "Quittance", "num_police": "Contrat", "date_echeance": "Échéance", "prime_ttc": "Prime TTC", "date_encaissement": "Encaissée le",
        "moyen": "Moyen", "num_recu": "Reçu", "date_depot_banque": "Déposée en banque le", "num_bordereau": "Bordereau", "date_remise": "Remise à l'assureur le",
        "delai_remise_j": "Délai de remise (j)", "statut": "Statut"})
    st.markdown("**Suivi de chaque quittance : encaissement, banque, remise à l'assureur**")
    tableau(tq, {"Prime TTC": "fcfa", "Échéance": "date", "Encaissée le": "date", "Déposée en banque le": "date", "Remise à l'assureur le": "date"})
    pied()


# =====================================================================
def page_sinistralite():
    bandeau("Sinistralité par assureur", "Contrats placés, primes, sinistres et rapport sinistres à primes (S/P).")
    vue = st.selectbox("Assureur", ["Tous les assureurs"] + ASSUREURS)
    x = SP if vue == "Tous les assureurs" else SP[SP.assureur == vue]
    st.caption("Sinistralité calculée sur toute la période, comme la fiche 08 du rapport.")
    pa, ch = x.prime_acquise.sum(), x.charge.sum()
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Contrats placés", f"{len(x)}")
    c2.metric("Primes acquises", millions(pa))
    c3.metric("Sinistres déclarés", f"{int(x.nb_sinistres.sum())}")
    c4.metric("Charge des sinistres", millions(ch))
    c5.metric("S/P", pct(ch / pa * 100 if pa else None))
    st.markdown('<p class="acs-note">Primes acquises : prime nette au prorata de la période couverte jusqu\'au 20 décembre 2026. '
                'Charge : montants payés et provisions des sinistres connus. Les sinistres survenus mais pas encore déclarés ne sont pas estimés '
                'dans cette version : le S/P des derniers mois est donc provisoire.</p>', unsafe_allow_html=True)

    axe = "assureur" if vue == "Tous les assureurs" else "branche"
    g = x.groupby(axe).agg(contrats=("num_police", "size"), primes=("prime_acquise", "sum"), nb=("nb_sinistres", "sum"),
                           payes=("payes", "sum"), provisions=("provisions", "sum"), charge=("charge", "sum"))
    g["sp"] = g.charge / g.primes * 100
    col1, col2 = st.columns(2)
    with col1:
        st.subheader(f"Primes acquises et charge des sinistres, par {axe}")
        st.plotly_chart(barres_groupees([lib(i) for i in g.index], [("Primes acquises", g.primes, NUIT2), ("Charge des sinistres", g.charge, ROUGE)], 340),
                        use_container_width=True)
    with col2:
        st.subheader(f"S/P par {axe}")
        gs = g.sort_values("sp", ascending=False)
        fig = go.Figure(go.Bar(x=[lib(i) for i in gs.index], y=gs.sp, marker_color=[ROUGE if v >= 80 else NUIT2 for v in gs.sp],
                               text=[pct(v) for v in gs.sp], textposition="outside", cliponaxis=False, hovertemplate="%{x} : %{text}<extra></extra>"))
        fig.add_hline(y=80, line_dash="dash", line_color=GRIS, annotation_text="Seuil d'attention 80 %", annotation_position="top right")
        fig.update_yaxes(title="%")
        st.plotly_chart(mise_en_page(fig, 340, legende=False), use_container_width=True)
    tg = g.reset_index().rename(columns={axe: axe.capitalize(), "contrats": "Contrats", "primes": "Primes acquises", "nb": "Sinistres",
                                         "payes": "Payés", "provisions": "Provisions", "charge": "Charge", "sp": "S/P"})
    tableau(tg, {"Primes acquises": "fcfa", "Payés": "fcfa", "Provisions": "fcfa", "Charge": "fcfa", "S/P": "pct"})

    st.subheader("Détail par contrat")
    tc = x.assign(sp=lambda d: (d.charge / d.prime_acquise * 100).where(d.prime_acquise > 0)).sort_values("charge", ascending=False)
    tc = tc[["num_police", "id_client", "assureur", "branche", "date_effet", "prime_acquise", "nb_sinistres", "charge", "sp"]].rename(columns={
        "num_police": "Contrat", "id_client": "Client", "assureur": "Assureur", "branche": "Branche", "date_effet": "Effet",
        "prime_acquise": "Primes acquises", "nb_sinistres": "Sinistres", "charge": "Charge", "sp": "S/P"})
    st.caption("Cliquez sur un contrat pour voir ses sinistres.")
    sel = tableau(tc, {"Primes acquises": "fcfa", "Charge": "fcfa", "S/P": "pct", "Effet": "date"}, 320, cle=f"sp_{vue}", selection=True)
    lignes = sel.selection.rows if sel and hasattr(sel, "selection") else []
    if lignes:
        pol = tc.iloc[lignes[0]]["Contrat"]
        s = SIN[SIN.num_police == pol].sort_values("date_survenance")
        st.markdown(f"**Sinistres du contrat {pol}**")
        ts = s[["num_sinistre", "date_survenance", "date_declaration", "montant_paye", "provision", "statut", "delai_reglement_j"]].rename(columns={
            "num_sinistre": "Sinistre", "date_survenance": "Survenu le", "date_declaration": "Déclaré le", "montant_paye": "Payé",
            "provision": "Provision", "statut": "Statut", "delai_reglement_j": "Délai de règlement (j)"})
        tableau(ts, {"Payé": "fcfa", "Provision": "fcfa", "Survenu le": "date", "Déclaré le": "date"})
    pied()


# =====================================================================
def page_points():
    bandeau("Points à vérifier", "Ce que les rapprochements font ressortir, avec l'action proposée. Chaque point est à confirmer avant toute démarche.")
    fin = R["fpv"]
    adm = R["adm"]
    com = fin[fin.categorie.isin(["Contrats", "Commissions", "Paiements"])]
    c1, c2, c3 = st.columns(3)
    c1.metric("Commissions à régulariser", millions(com.montant.sum()), help="Même total que l'écart de la page Synthèse, sur toute la période.")
    c2.metric("Encaissements à rapprocher", millions(fin[fin.categorie == "Encaissements"].montant.sum()))
    c3.metric("Points de suivi administratif", f"{len(adm)}", help="Décharges à archiver et délais de reversement : pas de montant en jeu.")
    renvoi("05, 06 et 07") if EST_RAPPORT else None
    st.markdown('<p class="acs-note">Toute la période, comme dans le rapport. Les contrats non enregistrés chez ACS apparaissent sans montant quand l\'assureur a bien payé la commission : '
                'il faut seulement les enregistrer.</p>', unsafe_allow_html=True)

    g = fin[fin.montant > 0].groupby("point").agg(n=("id", "size"), m=("montant", "sum")).sort_values("m")
    st.subheader("Montant par type de point")
    fig = go.Figure(go.Bar(y=g.index, x=g.m / 1e6, orientation="h", marker_color=[ROUGE if p in set(fin[fin.categorie == "Encaissements"].point) else NUIT2 for p in g.index],
                           text=[f"{millions(v)} ({n})" for v, n in zip(g.m, g.n)], textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}<br>%{text}<extra></extra>"))
    fig.update_xaxes(title="Millions de FCFA (nombre de points entre parenthèses)")
    fig.update_layout(margin=dict(r=90))
    st.plotly_chart(mise_en_page(fig, 440, legende=False), use_container_width=True)
    st.caption("En bleu foncé : commissions à régulariser par les assureurs. En rouge : encaissements clients à rapprocher.")

    c1, c2 = st.columns(2)
    cats = ["Contrats", "Commissions", "Paiements", "Encaissements"]
    cat = c1.multiselect("Catégorie", cats, default=cats)
    ass = c2.multiselect("Assureur", ASSUREURS, default=ASSUREURS)
    y = fin[fin.categorie.isin(cat) & fin.assureur.isin(ass)]
    t = y[["id", "categorie", "point", "assureur", "reference", "client", "responsable", "montant", "date", "detail", "action"]].rename(columns={
        "id": "N°", "categorie": "Catégorie", "point": "Point à vérifier", "assureur": "Assureur", "reference": "Référence", "client": "Client",
        "responsable": "Responsable", "montant": "Montant", "date": "Date d'origine", "detail": "Précision", "action": "Action proposée"})
    st.caption(f"{len(t)} point(s), {fcfa(y.montant.sum())}.")
    tableau(t, {"Montant": "fcfa", "Date d'origine": "date"}, 420)

    st.subheader("Encaissements à retracer")
    st.caption("Chaque montant est suivi du reçu remis au client jusqu'à la banque et au bordereau de remise à l'assureur (fiche 06 du rapport).")
    T = R["trace"].rename(columns={"point": "Point", "client": "Client", "responsable": "Responsable", "contrat": "Contrat", "assureur": "Assureur",
                                   "quittance": "Quittance", "echeance": "Échéance", "montant": "Montant", "recu": "Reçu", "date_enc": "Encaissé le",
                                   "moyen": "Moyen", "encaisse_par": "Encaissé par", "cheque": "Chèque n°", "banque": "Banque", "depuis": "Depuis (jours)",
                                   "action": "Action proposée"})
    tableau(T.sort_values("Montant", ascending=False), {"Montant": "fcfa", "Échéance": "date", "Encaissé le": "date"}, 360)
    with st.expander(f"Suivi administratif ({len(adm)} points, sans montant en jeu)"):
        ta = adm.groupby("point").size().rename("Nombre").reset_index().rename(columns={"point": "Point"})
        tableau(ta)
    pied()


# =====================================================================
def page_renouvellements():
    bandeau("Renouvellements à préparer", "Les contrats qui arrivent à échéance dans les trois prochains mois, avec le responsable à mobiliser.")
    ren = R["ren"]
    rm_ = R["ren_m"]
    cols = st.columns(len(rm_))
    for c, (m, r) in zip(cols, rm_.iterrows()):
        c.metric(m.capitalize(), f"{int(r.contrats)} contrats", help=f"{int(r.vigilance)} contrat(s) à sinistralité élevée")
        c.caption(f"{millions(r.commissions)} de commissions annuelles · {int(r.vigilance)} à S/P ≥ 80 %")
    mois = st.selectbox("Mois", list(rm_.index), format_func=str.capitalize)
    resp = st.multiselect("Responsable", sorted(ren.responsable.unique()), default=sorted(ren.responsable.unique()))
    x = ren[(ren.mois == mois) & ren.responsable.isin(resp)].copy()
    x["a_faire"] = x.apply(lambda r: "Préparer le dossier S/P" if r.sp >= 80 else ("Point annuel" if r.branche == "Vie et IFC" else "Appeler le client"), axis=1)
    t = x[["echeance", "contrat", "client", "responsable", "assureur", "branche", "prime", "commission", "sp", "a_faire"]].rename(columns={
        "echeance": "Échéance", "contrat": "Contrat", "client": "Client", "responsable": "Responsable", "assureur": "Assureur", "branche": "Branche",
        "prime": "Prime annuelle", "commission": "Commission", "sp": "S/P", "a_faire": "À faire"})
    st.caption(f"{len(t)} contrat(s). Même liste que la fiche 09 du rapport pour {rm_.index[0]}.")
    tableau(t, {"Échéance": "date", "Prime annuelle": "fcfa", "Commission": "fcfa", "S/P": "pct"}, 480)
    st.download_button("Télécharger la liste (CSV)", t.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                       file_name=f"renouvellements_{mois.replace(' ', '_')}.csv", mime="text/csv")
    pied()


pg = st.navigation([
    st.Page(page_synthese, title="Synthèse", icon=":material/dashboard:", default=True),
    st.Page(page_assureur, title="Commissions par assureur", icon=":material/account_balance:", url_path="assureurs"),
    st.Page(page_clients, title="Encaissements par client", icon=":material/groups:", url_path="clients"),
    st.Page(page_sinistralite, title="Sinistralité par assureur", icon=":material/health_and_safety:", url_path="sinistralite"),
    st.Page(page_points, title="Points à vérifier", icon=":material/fact_check:", url_path="points"),
    st.Page(page_renouvellements, title="Renouvellements", icon=":material/event_repeat:", url_path="renouvellements"),
])
pg.run()
