-- Durée moyenne des titres les plus ajoutés (top 10, 100, 1 000) comparée à celle de l'ensemble des titres.

WITH segments AS (
    -- Seuils de popularité étudiés (NULL = tous les titres)
    SELECT * FROM (VALUES
        (1, 'Top 10',         10),
        (2, 'Top 100',        100),
        (3, 'Top 1 000',      1000),
        (4, 'Tous les titres', NULL)
    ) AS s(ordre, segment, nb_max)
),

tracks AS (
    SELECT
        rang_popularite,
        duration_ms
    FROM {{ ref('int_track_popularity') }}
),

durees AS (
    -- Chaque titre compte une seule fois dans la moyenne de son segment
    SELECT
        s.ordre,
        s.segment,
        count(*)                       AS nb_titres,
        avg(t.duration_ms) / 1000      AS duree_moyenne_s,
        median(t.duration_ms) / 1000   AS duree_mediane_s
    FROM segments AS s
    INNER JOIN tracks AS t
        ON s.nb_max IS NULL OR t.rang_popularite <= s.nb_max
    GROUP BY s.ordre, s.segment
)

SELECT
    ordre,
    segment,
    nb_titres,
    round(duree_moyenne_s, 1) AS duree_moyenne_s,
    printf('%d:%02d', CAST(duree_moyenne_s AS BIGINT) // 60, CAST(duree_moyenne_s AS BIGINT) % 60) AS duree_moyenne_repr,
    round(duree_mediane_s, 1) AS duree_mediane_s,
    printf('%d:%02d', CAST(duree_mediane_s AS BIGINT) // 60, CAST(duree_mediane_s AS BIGINT) % 60) AS duree_mediane_repr
FROM durees
ORDER BY ordre
