-- Расширение модели геозон для импорта внешних источников (например, Dronesoner.no).
-- zone_type сохраняет прежнюю семантику: prohibited / restricted / caution.
-- zone_category описывает предметный тип зоны, restriction_status — условия полётов.
BEGIN;

ALTER TABLE arctic.restriction_zones
    ADD COLUMN IF NOT EXISTS zone_category TEXT,
    ADD COLUMN IF NOT EXISTS restriction_status TEXT,
    ADD COLUMN IF NOT EXISTS source_name TEXT,
    ADD COLUMN IF NOT EXISTS source_layer TEXT,
    ADD COLUMN IF NOT EXISTS source_id TEXT,
    ADD COLUMN IF NOT EXISTS source_attributes JSONB,
    ADD COLUMN IF NOT EXISTS source_dataset_date DATE,
    ADD COLUMN IF NOT EXISTS imported_at TIMESTAMPTZ NOT NULL DEFAULT now();

-- Защита от повторной загрузки одного объекта из того же источника и слоя.
-- Частичный индекс не затрагивает демонстрационные записи с NULL в source_*.
CREATE UNIQUE INDEX IF NOT EXISTS uq_restriction_zones_source_identity
    ON arctic.restriction_zones(source_name, source_layer, source_id)
    WHERE source_name IS NOT NULL
      AND source_layer IS NOT NULL
      AND source_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_restriction_zones_category_status
    ON arctic.restriction_zones(zone_category, restriction_status);

COMMIT;
