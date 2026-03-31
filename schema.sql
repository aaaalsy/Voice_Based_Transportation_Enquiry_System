-- ============================================================
-- Voice-Based Transport Enquiry System
-- Database Schema, Sample Data, Views, Stored Procedures
-- ============================================================

CREATE DATABASE IF NOT EXISTS transport_db;
USE transport_db;

-- ============================================================
-- TABLE: users
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    user_id   INT AUTO_INCREMENT PRIMARY KEY,
    name      VARCHAR(100) NOT NULL,
    contact   VARCHAR(20)  NOT NULL,
    password_hash VARCHAR(255) DEFAULT NULL,
    language  VARCHAR(10)  DEFAULT 'en',
    created_at TIMESTAMP   DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_contact (contact)
);

-- ============================================================
-- TABLE: transport
-- ============================================================
CREATE TABLE IF NOT EXISTS transport (
    transport_id   INT AUTO_INCREMENT PRIMARY KEY,
    type           VARCHAR(50)  NOT NULL,          -- 'bus' | 'train'
    route          VARCHAR(200) NOT NULL,
    departure_time TIME         NOT NULL,
    arrival_time   TIME         NOT NULL,
    operator       VARCHAR(100) DEFAULT NULL,
    total_seats    INT          DEFAULT 50,
    available_seats INT         DEFAULT 50,
    delay_minutes  INT          DEFAULT 0,         -- simulated delay
    status         ENUM('on_time','delayed','cancelled') DEFAULT 'on_time',
    CONSTRAINT chk_times CHECK (arrival_time > departure_time)
);

-- ============================================================
-- TABLE: queries
-- ============================================================
CREATE TABLE IF NOT EXISTS queries (
    query_id     INT AUTO_INCREMENT PRIMARY KEY,
    user_id      INT          NOT NULL,
    transport_id INT          DEFAULT NULL,
    query_text   TEXT         NOT NULL,
    intent       VARCHAR(100) DEFAULT NULL,
    response_text TEXT        DEFAULT NULL,
    query_time   TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)     REFERENCES users(user_id)     ON DELETE CASCADE,
    FOREIGN KEY (transport_id) REFERENCES transport(transport_id) ON DELETE SET NULL
);

-- ============================================================
-- SAMPLE DATA: users
-- ============================================================
INSERT INTO users (name, contact, language) VALUES
('Arjun Sharma',    '9876543210', 'en'),
('Priya Reddy',     '9876543211', 'te'),
('Mohammed Ali',    '9876543212', 'en'),
('Lakshmi Devi',    '9876543213', 'hi'),
('Ravi Kumar',      '9876543214', 'en'),
('Sunita Patel',    '9876543215', 'en'),
('Venkat Rao',      '9876543216', 'te'),
('Ananya Singh',    '9876543217', 'en');

-- ============================================================
-- SAMPLE DATA: transport (Bus routes in Andhra Pradesh/Telangana)
-- ============================================================
INSERT INTO transport (type, route, departure_time, arrival_time, operator, total_seats, available_seats, delay_minutes, status) VALUES
-- Buses
('bus',   'Hyderabad → Vijayawada',  '06:00:00', '11:30:00', 'TSRTC',    55, 12, 0,  'on_time'),
('bus',   'Hyderabad → Warangal',    '07:00:00', '09:30:00', 'TSRTC',    55, 28, 0,  'on_time'),
('bus',   'Hyderabad → Tirupati',    '08:00:00', '14:00:00', 'APSRTC',   45, 5,  15, 'delayed'),
('bus',   'Vijayawada → Hyderabad',  '06:30:00', '12:00:00', 'APSRTC',   55, 20, 0,  'on_time'),
('bus',   'Hyderabad → Vizag',       '20:00:00', '07:00:00', 'TSRTC',    45, 35, 0,  'on_time'),
('bus',   'Hyderabad → Nalgonda',    '09:00:00', '11:00:00', 'TSRTC',    55, 42, 0,  'on_time'),
('bus',   'Hyderabad → Karimnagar',  '10:00:00', '12:30:00', 'TSRTC',    55, 18, 0,  'on_time'),
('bus',   'Hyderabad → Vijayawada',  '12:00:00', '17:30:00', 'APSRTC',   55, 30, 0,  'on_time'),
('bus',   'Hyderabad → Vijayawada',  '22:00:00', '03:30:00', 'TSRTC',    55, 22, 0,  'on_time'),
('bus',   'Hyderabad → Warangal',    '14:00:00', '16:30:00', 'TSRTC',    55, 47, 0,  'on_time'),
-- Trains
('train', 'Hyderabad → Vijayawada',  '06:50:00', '10:40:00', 'Indian Railways', 300, 45,  0,  'on_time'),
('train', 'Hyderabad → Chennai',     '07:15:00', '14:05:00', 'Indian Railways', 300, 102, 0,  'on_time'),
('train', 'Hyderabad → Mumbai',      '14:30:00', '08:00:00', 'Indian Railways', 350, 80,  30, 'delayed'),
('train', 'Hyderabad → Delhi',       '15:45:00', '10:30:00', 'Indian Railways', 400, 210, 0,  'on_time'),
('train', 'Vijayawada → Hyderabad',  '05:30:00', '09:20:00', 'Indian Railways', 300, 33,  0,  'on_time'),
('train', 'Hyderabad → Bengaluru',   '06:00:00', '12:30:00', 'Indian Railways', 300, 88,  0,  'on_time'),
('train', 'Hyderabad → Tirupati',    '08:45:00', '15:15:00', 'Indian Railways', 250, 150, 20, 'delayed'),
('train', 'Hyderabad → Vizag',       '17:30:00', '05:45:00', 'Indian Railways', 300, 190, 0,  'on_time');

-- ============================================================
-- SAMPLE DATA: queries
-- ============================================================
INSERT INTO queries (user_id, transport_id, query_text, intent, query_time) VALUES
(1, 1,  'Next bus to Vijayawada',          'next_transport',      NOW() - INTERVAL 2 HOUR),
(1, 11, 'Train to Vijayawada timings',     'schedule_info',       NOW() - INTERVAL 1 HOUR),
(2, 3,  'Bus to Tirupati available?',      'availability_check',  NOW() - INTERVAL 3 HOUR),
(3, 12, 'Chennai express schedule',        'schedule_info',       NOW() - INTERVAL 4 HOUR),
(4, 1,  'Vijayawada bus next departure',   'next_transport',      NOW() - INTERVAL 5 HOUR),
(5, 2,  'Warangal bus timing',             'schedule_info',       NOW() - INTERVAL 6 HOUR),
(6, 13, 'Mumbai train delayed?',           'delay_status',        NOW() - INTERVAL 30 MIN),
(7, 1,  'Vijayawada route bus seats',      'availability_check',  NOW() - INTERVAL 2 DAY),
(8, 14, 'Delhi train seats',               'availability_check',  NOW() - INTERVAL 1 DAY),
(1, 5,  'Night bus Vizag available?',      'availability_check',  NOW() - INTERVAL 20 MIN),
(2, 16, 'Bangalore train schedule',        'schedule_info',       NOW() - INTERVAL 45 MIN),
(3, 1,  'Next Vijayawada bus',             'next_transport',      NOW() - INTERVAL 10 MIN);

-- ============================================================
-- VIEW: daily_query_summary
-- ============================================================
CREATE OR REPLACE VIEW daily_query_summary AS
SELECT
    DATE(q.query_time)   AS query_date,
    u.name               AS user_name,
    COUNT(q.query_id)    AS total_queries,
    GROUP_CONCAT(DISTINCT q.intent ORDER BY q.intent SEPARATOR ', ') AS intents_used
FROM queries q
JOIN users u ON q.user_id = u.user_id
GROUP BY DATE(q.query_time), u.user_id, u.name
ORDER BY query_date DESC, total_queries DESC;

-- ============================================================
-- VIEW: transport_usage_analytics
-- ============================================================
CREATE OR REPLACE VIEW transport_usage_analytics AS
SELECT
    t.transport_id,
    t.type,
    t.route,
    t.departure_time,
    t.arrival_time,
    t.status,
    t.delay_minutes,
    TIMEDIFF(t.arrival_time, t.departure_time) AS journey_duration,
    COUNT(q.query_id)      AS total_queries,
    t.total_seats,
    t.available_seats,
    (t.total_seats - t.available_seats) AS booked_seats,
    ROUND(((t.total_seats - t.available_seats) / t.total_seats) * 100, 1) AS occupancy_pct
FROM transport t
LEFT JOIN queries q ON t.transport_id = q.transport_id
GROUP BY t.transport_id
ORDER BY total_queries DESC;

-- ============================================================
-- VIEW: frequently_queried_routes
-- ============================================================
CREATE OR REPLACE VIEW frequently_queried_routes AS
SELECT
    t.route,
    t.type,
    COUNT(q.query_id) AS query_count,
    AVG(t.available_seats) AS avg_available_seats
FROM queries q
JOIN transport t ON q.transport_id = t.transport_id
GROUP BY t.route, t.type
ORDER BY query_count DESC;

-- ============================================================
-- STORED PROCEDURE: log_user_query
-- ============================================================
DELIMITER $$
CREATE PROCEDURE IF NOT EXISTS log_user_query(
    IN  p_user_id      INT,
    IN  p_transport_id INT,
    IN  p_query_text   TEXT,
    IN  p_intent       VARCHAR(100),
    IN  p_response     TEXT,
    OUT p_query_id     INT
)
BEGIN
    INSERT INTO queries (user_id, transport_id, query_text, intent, response_text)
    VALUES (p_user_id, p_transport_id, p_query_text, p_intent, p_response);
    SET p_query_id = LAST_INSERT_ID();
END$$
DELIMITER ;

-- ============================================================
-- STORED PROCEDURE: get_next_transport
-- ============================================================
DELIMITER $$
CREATE PROCEDURE IF NOT EXISTS get_next_transport(
    IN  p_route_keyword VARCHAR(200),
    IN  p_type          VARCHAR(50),
    IN  p_current_time  TIME
)
BEGIN
    SELECT
        transport_id,
        type,
        route,
        departure_time,
        arrival_time,
        TIMEDIFF(arrival_time, departure_time) AS journey_duration,
        operator,
        available_seats,
        delay_minutes,
        status,
        TIMEDIFF(departure_time, p_current_time) AS time_until_departure
    FROM transport
    WHERE route LIKE CONCAT('%', p_route_keyword, '%')
      AND (p_type IS NULL OR p_type = '' OR type = p_type)
      AND departure_time >= p_current_time
      AND status != 'cancelled'
    ORDER BY departure_time ASC
    LIMIT 5;
END$$
DELIMITER ;

-- ============================================================
-- ANALYTICAL SQL QUERIES
-- ============================================================

-- Q1: Most queried transport type
-- SELECT t.type, COUNT(q.query_id) AS query_count
-- FROM queries q JOIN transport t ON q.transport_id = t.transport_id
-- GROUP BY t.type ORDER BY query_count DESC;

-- Q2: Users with multiple queries in a day
-- SELECT u.name, DATE(q.query_time) AS day, COUNT(*) AS queries
-- FROM queries q JOIN users u ON q.user_id = u.user_id
-- GROUP BY u.user_id, DATE(q.query_time)
-- HAVING queries > 1 ORDER BY queries DESC;

-- Q3: Delayed transport
-- SELECT transport_id, type, route, departure_time, delay_minutes, status
-- FROM transport WHERE status = 'delayed' OR delay_minutes > 0;

-- Q4: User transport history (JOIN)
-- SELECT u.name, t.type, t.route, t.departure_time, t.arrival_time, q.query_time
-- FROM queries q
-- JOIN users u ON q.user_id = u.user_id
-- JOIN transport t ON q.transport_id = t.transport_id
-- ORDER BY q.query_time DESC;

-- Q5: Transport schedule by route
-- SELECT type, route, departure_time, arrival_time,
--        TIMEDIFF(arrival_time, departure_time) AS duration,
--        available_seats, status
-- FROM transport WHERE route LIKE '%Vijayawada%'
-- ORDER BY departure_time;
