-- Applied by load.py on every load: the five tables are dropped and recreated.
-- All times are UTC.

DROP TABLE IF EXISTS alerts, metrics, changes, dependencies, resources;

CREATE TABLE resources (
  id           VARCHAR(64)  PRIMARY KEY,
  name         VARCHAR(128) NOT NULL,
  layer        ENUM('service','logical','physical') NOT NULL,
  type         VARCHAR(32)  NOT NULL,
  owner_team   VARCHAR(64)  NULL,
  metadata     JSON         NOT NULL DEFAULT '{}',
  source       VARCHAR(64)  NOT NULL,
  last_seen_at DATETIME     NOT NULL,
  CONSTRAINT chk_layer_type CHECK (
       (layer = 'service'  AND type IN ('service', 'database'))
    OR (layer = 'logical'  AND type IN ('k8s_cluster', 'k8s_node', 'pod', 'vm'))
    OR (layer = 'physical' AND type IN ('host', 'rack', 'switch')))
);

-- from_id depends on, or runs on, to_id.
CREATE TABLE dependencies (
  from_id       VARCHAR(64) NOT NULL,
  to_id         VARCHAR(64) NOT NULL,
  relation_type ENUM('depends_on','runs_on') NOT NULL,
  metadata      JSON        NOT NULL DEFAULT '{}',
  source        VARCHAR(64) NOT NULL,
  last_seen_at  DATETIME    NOT NULL,
  PRIMARY KEY (from_id, to_id, relation_type),
  KEY idx_dep_to (to_id),
  FOREIGN KEY (from_id) REFERENCES resources (id),
  FOREIGN KEY (to_id)   REFERENCES resources (id),
  CONSTRAINT chk_not_self CHECK (from_id <> to_id)
);

CREATE TABLE changes (
  id          VARCHAR(64)  PRIMARY KEY,
  resource_id VARCHAR(64)  NOT NULL,
  changed_at  DATETIME     NOT NULL,
  change_type VARCHAR(32)  NOT NULL,
  summary     VARCHAR(255) NOT NULL,
  details     JSON         NOT NULL DEFAULT '{}',
  KEY idx_changes_resource_time (resource_id, changed_at),
  FOREIGN KEY (resource_id) REFERENCES resources (id)
);

CREATE TABLE metrics (
  resource_id VARCHAR(64) NOT NULL,
  metric_name VARCHAR(64) NOT NULL,
  ts          DATETIME    NOT NULL,
  value       DOUBLE      NOT NULL,
  PRIMARY KEY (resource_id, metric_name, ts),
  FOREIGN KEY (resource_id) REFERENCES resources (id)
);

CREATE TABLE alerts (
  id          VARCHAR(64)  PRIMARY KEY,
  resource_id VARCHAR(64)  NOT NULL,
  metric_name VARCHAR(64)  NOT NULL,
  fired_at    DATETIME     NOT NULL,
  severity    ENUM('warning','critical') NOT NULL,
  summary     VARCHAR(255) NOT NULL,
  KEY idx_alerts_resource_time (resource_id, fired_at),
  FOREIGN KEY (resource_id) REFERENCES resources (id)
);
