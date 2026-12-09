-- Перенос импортированных геозон Dronesoner.no из staging в arctic.
-- Исходные таблицы staging не изменяются и сохраняются как архив импорта.
-- Повторный запуск безопасен благодаря uq_restriction_zones_source_identity.

BEGIN;

WITH source_rows AS (
    SELECT
        'dronesoner.no'::TEXT AS source_name,
        'dronesoner_ambassader'::TEXT AS source_layer,
        id::TEXT AS source_id,
        NULLIF(BTRIM("Name"), '') AS name,
        'restricted'::TEXT AS zone_type,
        'embassy'::TEXT AS zone_category,
        'permission_required'::TEXT AS restriction_status,
        description,
        "begin" AS valid_from,
        "end" AS valid_to,
        geom,
        jsonb_build_object(
            'id', id,
            'import_batch_id', to_jsonb(s) -> 'import_batch_id',
            'Name', "Name",
            'description', description,
            'timestamp', "timestamp",
            'begin', "begin",
            'end', "end",
            'altitudeMode', "altitudeMode",
            'tessellate', tessellate,
            'extrude', extrude,
            'visibility', visibility,
            'drawOrder', "drawOrder",
            'icon', icon
        ) AS source_attributes
    FROM staging.dronesoner_ambassader AS s

    UNION ALL

    SELECT
        'dronesoner.no',
        'dronesoner_fareomrader',
        id::TEXT,
        NULLIF(BTRIM("Name"), ''),
        'caution',
        'danger_area',
        'activity_dependent',
        description,
        "begin",
        "end",
        geom,
        jsonb_build_object(
            'id', id,
            'import_batch_id', to_jsonb(s) -> 'import_batch_id',
            'Name', "Name",
            'description', description,
            'timestamp', "timestamp",
            'begin', "begin",
            'end', "end",
            'altitudeMode', "altitudeMode",
            'tessellate', tessellate,
            'extrude', extrude,
            'visibility', visibility,
            'drawOrder', "drawOrder",
            'icon', icon
        )
    FROM staging.dronesoner_fareomrader AS s

    UNION ALL

    SELECT
        'dronesoner.no',
        'dronesoner_fareomrader_notam',
        id::TEXT,
        NULLIF(BTRIM("Name"), ''),
        'caution',
        'notam',
        'notam_activation_required',
        description,
        "begin",
        "end",
        geom,
        jsonb_build_object(
            'id', id,
            'import_batch_id', to_jsonb(s) -> 'import_batch_id',
            'Name', "Name",
            'description', description,
            'timestamp', "timestamp",
            'begin', "begin",
            'end', "end",
            'altitudeMode', "altitudeMode",
            'tessellate', tessellate,
            'extrude', extrude,
            'visibility', visibility,
            'drawOrder', "drawOrder",
            'icon', icon
        )
    FROM staging.dronesoner_fareomrader_notam AS s
),
normalized AS (
    SELECT
        source_name,
        source_layer,
        source_id,
        COALESCE(name, source_layer || ' #' || source_id) AS name,
        zone_type,
        zone_category,
        restriction_status,
        description,
        valid_from,
        valid_to,
        ST_Multi(
            ST_CollectionExtract(
                ST_MakeValid(ST_Force2D(geom)),
                3
            )
        )::geometry(MultiPolygon, 4326) AS zone_geom,
        source_attributes
    FROM source_rows
    WHERE geom IS NOT NULL
      AND NOT ST_IsEmpty(geom)
)
INSERT INTO arctic.restriction_zones (
    name,
    zone_type,
    zone_category,
    restriction_status,
    description,
    valid_from,
    valid_to,
    zone_geom,
    source_name,
    source_layer,
    source_id,
    source_attributes
)
SELECT
    name,
    zone_type,
    zone_category,
    restriction_status,
    description,
    valid_from,
    valid_to,
    zone_geom,
    source_name,
    source_layer,
    source_id,
    source_attributes
FROM normalized
WHERE NOT ST_IsEmpty(zone_geom)
ON CONFLICT (source_name, source_layer, source_id)
    WHERE source_name IS NOT NULL
      AND source_layer IS NOT NULL
      AND source_id IS NOT NULL
DO NOTHING;

DO $$
DECLARE
    v_total BIGINT;
    v_embassies BIGINT;
    v_danger BIGINT;
    v_notam BIGINT;
BEGIN
    SELECT COUNT(*)
      INTO v_total
      FROM arctic.restriction_zones
     WHERE source_name = 'dronesoner.no';

    SELECT COUNT(*)
      INTO v_embassies
      FROM arctic.restriction_zones
     WHERE source_name = 'dronesoner.no'
       AND source_layer = 'dronesoner_ambassader';

    SELECT COUNT(*)
      INTO v_danger
      FROM arctic.restriction_zones
     WHERE source_name = 'dronesoner.no'
       AND source_layer = 'dronesoner_fareomrader';

    SELECT COUNT(*)
      INTO v_notam
      FROM arctic.restriction_zones
     WHERE source_name = 'dronesoner.no'
       AND source_layer = 'dronesoner_fareomrader_notam';

    RAISE NOTICE
        'Dronesoner migration complete. Total: %, embassies: %, danger areas: %, NOTAM areas: %.',
        v_total, v_embassies, v_danger, v_notam;
END;
$$;

COMMIT;

-- Контроль результата:
-- SELECT source_layer, zone_category, zone_type, restriction_status, COUNT(*)
-- FROM arctic.restriction_zones
-- WHERE source_name = 'dronesoner.no'
-- GROUP BY source_layer, zone_category, zone_type, restriction_status
-- ORDER BY source_layer;
