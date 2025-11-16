-- ============================================================================
-- Example SQL Queries for Zone File Backend
-- ============================================================================
--
-- This file contains example queries for analyzing .com domain data
-- stored in the PostgreSQL database.
--
-- Tables:
--   - com_domains: Current snapshot of .com domains
--   - domain_changes: Historical changes (added/dropped)
--   - load_stats: Load run metadata
--
-- Indexes ensure efficient query performance on large datasets.
-- ============================================================================


-- ============================================================================
-- 1. How many domains start with "ab" in the current snapshot?
-- ============================================================================
-- Uses: idx_com_domains_domain_prefix (text_pattern_ops)

SELECT COUNT(*) AS domain_count
FROM com_domains
WHERE domain LIKE 'ab%.com';

-- Alternative using prefix2 (faster for 2-char prefixes):
SELECT COUNT(*) AS domain_count
FROM com_domains
WHERE prefix2 = 'ab';


-- ============================================================================
-- 2. How many domains have length = 5?
-- ============================================================================
-- Uses: idx_com_domains_length

SELECT COUNT(*) AS domain_count
FROM com_domains
WHERE length = 5;

-- Get some examples:
SELECT domain, name_only
FROM com_domains
WHERE length = 5
LIMIT 100;


-- ============================================================================
-- 3. How many domains have length between 5 and 7?
-- ============================================================================
-- Uses: idx_com_domains_length

SELECT COUNT(*) AS domain_count
FROM com_domains
WHERE length BETWEEN 5 AND 7;

-- Breakdown by length:
SELECT length, COUNT(*) AS domain_count
FROM com_domains
WHERE length BETWEEN 5 AND 7
GROUP BY length
ORDER BY length;


-- ============================================================================
-- 4. On 2025-11-12, how many added domains:
--    - start with "ai", and
--    - have length between 5 and 8?
-- ============================================================================
-- Uses: idx_changes_date_prefix2_length_type

SELECT COUNT(*) AS added_count
FROM domain_changes
WHERE change_date = '2025-11-12'
  AND change_type = 1  -- 1 = added
  AND prefix2 = 'ai'
  AND length BETWEEN 5 AND 8;

-- Get some examples:
SELECT domain, length
FROM domain_changes
WHERE change_date = '2025-11-12'
  AND change_type = 1
  AND prefix2 = 'ai'
  AND length BETWEEN 5 AND 8
ORDER BY length, domain
LIMIT 100;


-- ============================================================================
-- 5. Length-bucket counts in current snapshot
--    Buckets: 1-3, 4, 5, 6, 7, 8, 9, 10+
-- ============================================================================
-- Uses: idx_com_domains_length

SELECT
    CASE
        WHEN length BETWEEN 1 AND 3 THEN '1-3'
        WHEN length = 4 THEN '4'
        WHEN length = 5 THEN '5'
        WHEN length = 6 THEN '6'
        WHEN length = 7 THEN '7'
        WHEN length = 8 THEN '8'
        WHEN length = 9 THEN '9'
        WHEN length >= 10 THEN '10+'
        ELSE 'other'
    END AS length_bucket,
    COUNT(*) AS domain_count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER(), 2) AS percentage
FROM com_domains
GROUP BY length_bucket
ORDER BY
    CASE length_bucket
        WHEN '1-3' THEN 1
        WHEN '4' THEN 2
        WHEN '5' THEN 3
        WHEN '6' THEN 4
        WHEN '7' THEN 5
        WHEN '8' THEN 6
        WHEN '9' THEN 7
        WHEN '10+' THEN 8
        ELSE 99
    END;


-- ============================================================================
-- Additional Useful Queries
-- ============================================================================

-- Top 20 most common prefixes (2-char) in current snapshot:
SELECT prefix2, COUNT(*) AS domain_count
FROM com_domains
WHERE prefix2 IS NOT NULL
GROUP BY prefix2
ORDER BY domain_count DESC
LIMIT 20;


-- Top 20 most common lengths in current snapshot:
SELECT length, COUNT(*) AS domain_count
FROM com_domains
GROUP BY length
ORDER BY domain_count DESC
LIMIT 20;


-- Daily added/dropped summary for the last 30 days:
SELECT
    change_date,
    SUM(CASE WHEN change_type = 1 THEN 1 ELSE 0 END) AS added_count,
    SUM(CASE WHEN change_type = 2 THEN 1 ELSE 0 END) AS dropped_count,
    SUM(CASE WHEN change_type = 1 THEN 1 ELSE -1 END) AS net_change
FROM domain_changes
WHERE change_date >= CURRENT_DATE - INTERVAL '30 days'
GROUP BY change_date
ORDER BY change_date DESC;


-- Top 20 prefixes by added domains on a specific date:
SELECT
    prefix2,
    COUNT(*) AS added_count
FROM domain_changes
WHERE change_date = '2025-11-12'  -- Change to desired date
  AND change_type = 1  -- added
  AND prefix2 IS NOT NULL
GROUP BY prefix2
ORDER BY added_count DESC
LIMIT 20;


-- Average length of added vs dropped domains on a specific date:
SELECT
    CASE WHEN change_type = 1 THEN 'Added' ELSE 'Dropped' END AS change,
    ROUND(AVG(length), 2) AS avg_length,
    MIN(length) AS min_length,
    MAX(length) AS max_length,
    COUNT(*) AS domain_count
FROM domain_changes
WHERE change_date = '2025-11-12'  -- Change to desired date
GROUP BY change_type;


-- Find specific domain history:
SELECT
    change_date,
    CASE WHEN change_type = 1 THEN 'Added' ELSE 'Dropped' END AS change,
    length
FROM domain_changes
WHERE domain = 'example.com'  -- Change to desired domain
ORDER BY change_date DESC;


-- Load statistics summary:
SELECT
    snapshot_date,
    is_base,
    domains_loaded,
    domains_added,
    domains_dropped,
    ROUND(duration_seconds::numeric, 2) AS duration_seconds,
    status,
    run_date
FROM load_stats
ORDER BY snapshot_date DESC
LIMIT 30;


-- Total current domains count:
SELECT COUNT(*) AS total_domains
FROM com_domains;


-- Database size information:
SELECT
    pg_size_pretty(pg_total_relation_size('com_domains')) AS com_domains_size,
    pg_size_pretty(pg_total_relation_size('domain_changes')) AS domain_changes_size,
    pg_size_pretty(pg_total_relation_size('load_stats')) AS load_stats_size,
    pg_size_pretty(pg_database_size(current_database())) AS total_database_size;


-- ============================================================================
-- Performance Tips
-- ============================================================================
--
-- 1. Prefix queries: Use prefix2 column for 2-char prefixes (faster)
--    Example: WHERE prefix2 = 'ab'
--    Instead of: WHERE domain LIKE 'ab%'
--
-- 2. Length queries: Always use the indexed length column
--    Example: WHERE length = 5
--    Instead of: WHERE LENGTH(name_only) = 5
--
-- 3. Date range queries on domain_changes: Always include change_date
--    The idx_changes_date_type index makes these very fast
--
-- 4. Combined filters: Use idx_changes_date_prefix2_length_type
--    Order matters: change_date, prefix2, length, change_type
--
-- 5. For very large result sets, use LIMIT and pagination
--
-- ============================================================================
