# Dashboard Streamlit : visualise les marts dbt (couche gold) de gold/warehouse.duckdb.
#
# Lancement depuis la racine du projet :
#   source .venv/bin/activate
#   streamlit run src/dashboard.py
#
# Le dashboard ne lit QUE les tables des marts (pas de Parquet silver) : pas besoin de `ulimit -n`.
# Chaque requête ouvre une connexion en lecture seule puis la ferme aussitôt, pour ne pas bloquer `dbt build`.
# Les filtres sont regroupés dans la barre latérale, une section par onglet (clés de session préfixées « f_ »).

from pathlib import Path

import altair as alt
import duckdb
import pandas as pd
import streamlit as st

DB_PATH = Path(__file__).resolve().parent.parent / "gold" / "warehouse.duckdb"
COULEUR = "#2a78d6"          # série unique
COULEUR_2 = "#eb6834"        # 2e série (médiane)
MESURES = {"Moyenne": "duree_moyenne_s", "Médiane": "duree_mediane_s"}
CRITERES = {"Nombre de playlists": "nb_playlists", "Nombre d'occurrences": "nb_occurrences"}
MARTS_ARTISTES = {"beyonce_tracks": "Beyoncé", "drake_tracks": "Drake"}

st.set_page_config(page_title="Spotify MPD — Gold", page_icon="🎧", layout="wide")


# --------------------------------------------------------------------------- #
# Utilitaires
# --------------------------------------------------------------------------- #
@st.cache_data(show_spinner=False)
def requete(sql: str) -> pd.DataFrame:
    """Exécute une requête sur la base gold en lecture seule (connexion fermée après usage)."""
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        return con.sql(sql).df()


def sql_liste(valeurs: list[str]) -> str:
    """Liste SQL de chaînes échappées, pour une clause IN (...)."""
    return ", ".join("'" + v.replace("'", "''") + "'" for v in sorted(valeurs))


def nombre(n) -> str:
    """Entier formaté avec espace comme séparateur de milliers."""
    return f"{int(n):,}".replace(",", " ")


def mmss(secondes: float) -> str:
    s = int(secondes)
    return f"{s // 60}:{s % 60:02d}"


def barres_horizontales(df: pd.DataFrame, label: str, valeur: str, titre_valeur: str, tooltip: list) -> alt.Chart:
    """Barres horizontales triées par valeur décroissante, une seule couleur, tooltip au survol."""
    return (
        alt.Chart(df)
        .mark_bar(color=COULEUR, cornerRadiusEnd=4, size=14)
        .encode(
            x=alt.X(f"{valeur}:Q", title=titre_valeur, axis=alt.Axis(grid=True, gridOpacity=0.3)),
            y=alt.Y(f"{label}:N", sort="-x", title=None, axis=alt.Axis(labelLimit=260)),
            tooltip=tooltip,
        )
        .properties(height=max(28 * len(df), 120))
    )


def reinitialiser_filtres():
    for cle in [k for k in st.session_state if k.startswith("f_")]:
        del st.session_state[cle]


if not DB_PATH.exists():
    st.error(f"Base introuvable : {DB_PATH}. Lancer d'abord `dbt build --profiles-dir .`.")
    st.stop()

# --------------------------------------------------------------------------- #
# Chargement des marts (petites tables) + barre latérale
# --------------------------------------------------------------------------- #
tracks = requete("SELECT * FROM top_20_love_tracks ORDER BY nb_playlists DESC, nb_occurrences DESC")
artists = requete("SELECT * FROM top_20_love_artists ORDER BY nb_playlists DESC, nb_occurrences DESC")
duree = requete("SELECT * FROM duree_moyenne_top_tracks ORDER BY ordre")

sb = st.sidebar
sb.title("🎛️ Filtres")
sb.button("↺ Réinitialiser les filtres", on_click=reinitialiser_filtres, width="stretch")

# --- Playlists « love »
sb.header("💘 Playlists « love »")
love_top_n = sb.slider("Nombre d'éléments affichés", 5, 20, 20, key="f_love_top_n")
love_critere = sb.radio("Classer par", list(CRITERES), key="f_love_critere",
                        help="Critère du mart : nombre de playlists distinctes ; les occurrences comptent les doublons.")
artistes_love = sorted(set(tracks["artist_name"]) | set(artists["artist_name"]))
love_artistes = sb.multiselect("Artistes", artistes_love, key="f_love_artistes",
                               placeholder="Tous les artistes")
love_recherche = sb.text_input("Rechercher un titre", key="f_love_recherche", placeholder="ex. love")

# --- Durée
sb.header("⏱️ Durée des titres populaires")
duree_segments = sb.multiselect("Segments", duree["segment"].tolist(), default=duree["segment"].tolist(),
                                key="f_duree_segments")
duree_mesures = sb.multiselect("Mesures", list(MESURES), default=list(MESURES), key="f_duree_mesures")

# --- Beyoncé & Drake
sb.header("🎤 Beyoncé & Drake")
choix = sb.radio("Mart", list(MARTS_ARTISTES), format_func=MARTS_ARTISTES.get, horizontal=True, key="f_mart")
noms = requete(f"""
    SELECT artist_name, count(*) AS nb_occurrences
    FROM {choix}
    GROUP BY artist_name
    ORDER BY nb_occurrences DESC
""")
selection = sb.multiselect(
    "Artistes", noms["artist_name"].tolist(), default=noms["artist_name"].iloc[:1].tolist(),
    key=f"f_artistes_{choix}",
    help="Le mart filtre sur l'URI Spotify de l'artiste : pas d'homonymes (Nick Drake, Drake Bell…).",
)
if selection:
    filtre_artistes = f"artist_name IN ({sql_liste(selection)})"
    albums_dispo = requete(f"""
        SELECT album_name, count(DISTINCT playlist_id) AS nb_playlists
        FROM {choix} WHERE {filtre_artistes}
        GROUP BY album_name ORDER BY nb_playlists DESC
    """)["album_name"].tolist()
    bornes = requete(f"SELECT min(duration_s) AS mn, max(duration_s) AS mx FROM {choix} WHERE {filtre_artistes}").iloc[0]
    # Clés dépendantes de la sélection : les options changent quand les artistes changent
    suffixe = f"{choix}_{abs(hash(tuple(sorted(selection))))}"
    sel_albums = sb.multiselect("Albums", albums_dispo, key=f"f_albums_{suffixe}", placeholder="Tous les albums",
                                help="Triés par nombre de playlists.")
    d_min, d_max = int(bornes["mn"] // 30) * 0.5, (int(bornes["mx"] // 30) + 1) * 0.5
    sel_duree = sb.slider("Durée du titre (minutes)", d_min, d_max, (d_min, d_max), step=0.5,
                          key=f"f_duree_{suffixe}")
    artiste_top_n = sb.slider("Nombre de titres affichés", 5, 30, 15, key="f_artiste_top_n")

# --------------------------------------------------------------------------- #
# En-tête
# --------------------------------------------------------------------------- #
st.title("🎧 Spotify Million Playlist Dataset — couche gold")
st.caption(
    "Données issues des marts dbt (`gold/warehouse.duckdb`). Filtres dans le menu de gauche. "
    "Après un `dbt build`, utiliser le menu ⋮ → *Clear cache* pour rafraîchir."
)

onglet_love, onglet_duree, onglet_artistes = st.tabs(
    ["💘 Playlists « love »", "⏱️ Durée des titres populaires", "🎤 Beyoncé & Drake"]
)

# --------------------------------------------------------------------------- #
# Onglet 1 : top_20_love_tracks / top_20_love_artists
# --------------------------------------------------------------------------- #
with onglet_love:
    st.markdown(
        "Playlists dont le nom contient *love* (insensible à la casse, inclut aussi *lovely*, *loved*…). "
        "Les marts ne contiennent que le **top 20** : les filtres s'appliquent à l'intérieur de ce top."
    )
    critere = CRITERES[love_critere]
    autre = "nb_occurrences" if critere == "nb_playlists" else "nb_playlists"

    t = tracks.copy()
    a = artists.copy()
    if love_artistes:
        t = t[t["artist_name"].isin(love_artistes)]
        a = a[a["artist_name"].isin(love_artistes)]
    if love_recherche:
        t = t[t["track_name"].str.contains(love_recherche, case=False, regex=False)]
    t = t.sort_values([critere, autre], ascending=False).head(love_top_n)
    a = a.sort_values([critere, autre], ascending=False).head(love_top_n)

    c1, c2, c3 = st.columns(3)
    if not t.empty:
        c1.metric("Titre n°1", t.iloc[0]["track_name"], f"{nombre(t.iloc[0][critere])} {critere.removeprefix("nb_")}",
                  delta_color="off")
    if not a.empty:
        c2.metric("Artiste n°1", a.iloc[0]["artist_name"], f"{nombre(a.iloc[0][critere])} {critere.removeprefix("nb_")}",
                  delta_color="off")
        c3.metric("Titres distincts de l'artiste n°1", int(a.iloc[0]["nb_titres_distincts"]))

    tooltip_communs = [alt.Tooltip("nb_playlists:Q", title="Playlists", format=","),
                       alt.Tooltip("nb_occurrences:Q", title="Occurrences", format=",")]
    gauche, droite = st.columns(2)
    with gauche:
        st.subheader(f"Titres ({len(t)})")
        if t.empty:
            st.info("Aucun titre du top 20 ne correspond aux filtres.")
        else:
            t["libelle"] = t["track_name"] + " — " + t["artist_name"]
            st.altair_chart(barres_horizontales(
                t, "libelle", critere, love_critere,
                [alt.Tooltip("track_name:N", title="Titre"), alt.Tooltip("artist_name:N", title="Artiste")]
                + tooltip_communs,
            ), width="stretch")
    with droite:
        st.subheader(f"Artistes ({len(a)})")
        if a.empty:
            st.info("Aucun des artistes sélectionnés n'est dans le top 20 des artistes.")
        else:
            st.altair_chart(barres_horizontales(
                a, "artist_name", critere, love_critere,
                [alt.Tooltip("artist_name:N", title="Artiste")] + tooltip_communs
                + [alt.Tooltip("nb_titres_distincts:Q", title="Titres distincts")],
            ), width="stretch")

    with st.expander("Voir les tables"):
        st.dataframe(t.drop(columns="libelle", errors="ignore"), hide_index=True, width="stretch")
        st.dataframe(a, hide_index=True, width="stretch")

# --------------------------------------------------------------------------- #
# Onglet 2 : duree_moyenne_top_tracks
# --------------------------------------------------------------------------- #
with onglet_duree:
    st.markdown(
        "Les titres les plus ajoutés aux playlists sont-ils plus courts ? "
        "Durée moyenne et médiane du top 10 / 100 / 1 000 comparées à l'ensemble des titres."
    )
    d = duree[duree["segment"].isin(duree_segments)]
    if d.empty or not duree_mesures:
        st.info("Sélectionner au moins un segment et une mesure dans le menu de gauche.")
    else:
        tous = duree[duree["segment"] == "Tous les titres"].iloc[0]   # référence, même si non affichée
        mesure_ref = duree_mesures[0]
        col_ref = MESURES[mesure_ref]
        st.caption(f"Chiffres clés : **{mesure_ref.lower()}** (écart vs l'ensemble des titres).")
        cols = st.columns(len(d))
        for col, (_, ligne) in zip(cols, d.iterrows()):
            ecart = ligne[col_ref] - tous[col_ref]
            col.metric(
                f"{ligne['segment']} ({nombre(ligne['nb_titres'])} titres)",
                ligne[col_ref.removesuffix("_s") + "_repr"],   # format h:mm calculé par le mart
                None if ligne["segment"] == "Tous les titres" else f"{ecart:+.1f} s vs tous",
                delta_color="inverse",
            )

        long = d.melt(id_vars=["ordre", "segment"], value_vars=[MESURES[m] for m in duree_mesures],
                      var_name="mesure", value_name="secondes")
        long["mesure"] = long["mesure"].map({v: k for k, v in MESURES.items()})
        long["repr"] = long["secondes"].apply(mmss)

        graphe = (
            alt.Chart(long)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("segment:N", sort=d["segment"].tolist(), title=None, axis=alt.Axis(labelAngle=0)),
                xOffset=alt.XOffset("mesure:N", sort=list(MESURES)),
                y=alt.Y("secondes:Q", title="Durée (secondes)", axis=alt.Axis(gridOpacity=0.3)),
                # Domaine fixe : la couleur suit la mesure, même si l'une est masquée
                color=alt.Color("mesure:N", title=None,
                                scale=alt.Scale(domain=list(MESURES), range=[COULEUR, COULEUR_2]),
                                legend=alt.Legend(orient="top")),
                tooltip=[alt.Tooltip("segment:N", title="Segment"), alt.Tooltip("mesure:N", title="Mesure"),
                         alt.Tooltip("repr:N", title="Durée"),
                         alt.Tooltip("secondes:Q", title="Secondes", format=".1f")],
            )
            .properties(height=380)
        )
        st.altair_chart(graphe, width="stretch")
        st.info(
            "La moyenne de l'ensemble est tirée vers le haut par des titres très longs (podcasts, mix…), "
            "alors que les médianes sont quasi identiques (~3:45) : l'écart vient surtout de la queue de distribution."
        )
        with st.expander("Voir la table"):
            st.dataframe(d, hide_index=True, width="stretch")

# --------------------------------------------------------------------------- #
# Onglet 3 : beyonce_tracks / drake_tracks
# --------------------------------------------------------------------------- #
with onglet_artistes:
    st.markdown(f"Mart **`{choix}`** : une ligne par apparition d'un titre dans une playlist.")
    if not selection:
        st.warning("Sélectionner au moins un artiste dans le menu de gauche.")
    else:
        conditions = [filtre_artistes, f"duration_s BETWEEN {sel_duree[0] * 60} AND {sel_duree[1] * 60}"]
        if sel_albums:
            conditions.append(f"album_name IN ({sql_liste(sel_albums)})")
        where = " AND ".join(conditions)

        stats = requete(f"""
            SELECT
                count(*)                     AS nb_occurrences,
                count(DISTINCT playlist_id)  AS nb_playlists,
                count(DISTINCT track_uri)    AS nb_titres,
                count(DISTINCT album_uri)    AS nb_albums,
                median(duration_s)           AS duree_mediane_s
            FROM {choix}
            WHERE {where}
        """).iloc[0]

        if stats["nb_occurrences"] == 0:
            st.info("Aucun titre ne correspond aux filtres.")
        else:
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Apparitions", nombre(stats["nb_occurrences"]))
            m2.metric("Playlists", nombre(stats["nb_playlists"]),
                      f"{stats['nb_playlists'] / 10_000:.1f} % des 1 M playlists", delta_color="off")
            m3.metric("Titres distincts", int(stats["nb_titres"]))
            m4.metric("Albums distincts", int(stats["nb_albums"]))
            m5.metric("Durée médiane", mmss(stats["duree_mediane_s"]))

            top_titres = requete(f"""
                SELECT
                    any_value(track_name)        AS track_name,
                    any_value(artist_name)       AS artist_name,
                    any_value(album_name)        AS album_name,
                    any_value(duration_repr)     AS duree,
                    count(DISTINCT playlist_id)  AS nb_playlists
                FROM {choix}
                WHERE {where}
                GROUP BY track_uri
                ORDER BY nb_playlists DESC, track_name
                LIMIT {artiste_top_n}
            """)
            top_albums = requete(f"""
                SELECT
                    any_value(album_name)        AS album_name,
                    count(DISTINCT playlist_id)  AS nb_playlists,
                    count(DISTINCT track_uri)    AS nb_titres
                FROM {choix}
                WHERE {where}
                GROUP BY album_uri
                ORDER BY nb_playlists DESC, album_name
                LIMIT 10
            """)

            g, dr = st.columns([3, 2])
            with g:
                st.subheader(f"Top {len(top_titres)} titres")
                st.altair_chart(barres_horizontales(
                    top_titres, "track_name", "nb_playlists", "Nombre de playlists",
                    [alt.Tooltip("track_name:N", title="Titre"), alt.Tooltip("artist_name:N", title="Artiste"),
                     alt.Tooltip("album_name:N", title="Album"), alt.Tooltip("duree:N", title="Durée"),
                     alt.Tooltip("nb_playlists:Q", title="Playlists", format=",")],
                ), width="stretch")
            with dr:
                st.subheader(f"Top {len(top_albums)} albums")
                st.altair_chart(barres_horizontales(
                    top_albums, "album_name", "nb_playlists", "Playlists contenant ≥ 1 titre",
                    [alt.Tooltip("album_name:N", title="Album"),
                     alt.Tooltip("nb_playlists:Q", title="Playlists", format=","),
                     alt.Tooltip("nb_titres:Q", title="Titres distincts")],
                ), width="stretch")

            with st.expander("Voir la table des titres"):
                st.dataframe(top_titres, hide_index=True, width="stretch")
