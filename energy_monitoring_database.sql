-- Electricity Energy Monitoring Database
-- Database engine: MySQL 8.0+
-- Run this script in MySQL Workbench or the MySQL command line.

CREATE DATABASE IF NOT EXISTS energy_monitoring;
USE energy_monitoring;

-- Main table: one row per appliance/meter reading.
CREATE TABLE IF NOT EXISTS energy_readings (
    reading_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    building_id VARCHAR(30) NOT NULL,
    building_name VARCHAR(120) NOT NULL,
    meter_id VARCHAR(30) NOT NULL,
    date_time DATETIME NOT NULL,
    energy_consumption DECIMAL(12,3) NOT NULL,
    peak_demand DECIMAL(12,3) NOT NULL,
    appliance_name VARCHAR(120) NOT NULL,
    appliance_power DECIMAL(12,3) NOT NULL,
    electricity_rate DECIMAL(10,4) NOT NULL,
    electricity_cost DECIMAL(12,2) NOT NULL,
    energy_status ENUM('normal', 'abnormal') NOT NULL DEFAULT 'normal',

    CONSTRAINT chk_energy_consumption CHECK (energy_consumption >= 0),
    CONSTRAINT chk_peak_demand CHECK (peak_demand >= 0),
    CONSTRAINT chk_appliance_power CHECK (appliance_power >= 0),
    CONSTRAINT chk_electricity_rate CHECK (electricity_rate >= 0),
    CONSTRAINT chk_electricity_cost CHECK (electricity_cost >= 0),

    INDEX idx_building_time (building_id, date_time),
    INDEX idx_meter_time (meter_id, date_time),
    INDEX idx_energy_status (energy_status)
);

-- Sample records for testing. Replace these with your actual readings.
INSERT INTO energy_readings
(building_id, building_name, meter_id, date_time, energy_consumption,
 peak_demand, appliance_name, appliance_power, electricity_rate,
 electricity_cost, energy_status)
VALUES
('B001', 'Main Block', 'MTR001', '2026-12-01 09:00:00', 12.500, 5.200, 'Air Conditioner', 1.500, 8.0000, 100.00, 'normal'),
('B001', 'Main Block', 'MTR001', '2026-12-01 10:00:00', 18.000, 7.800, 'Computer Lab', 2.000, 8.0000, 144.00, 'normal'),
('B002', 'Science Block', 'MTR002', '2026-12-01 09:00:00', 35.750, 15.500, 'Laboratory Equipment', 4.500, 8.0000, 286.00, 'abnormal'),
('B003', 'Library Block', 'MTR003', '2026-12-01 11:00:00', 8.250, 3.100, 'Lighting', 0.800, 8.0000, 66.00, 'normal'),
('B002', 'Science Block', 'MTR002', '2026-12-02 09:00:00', 14.000, 6.000, 'Air Conditioner', 1.500, 8.0000, 112.00, 'normal');

-- Quick verification queries:
SELECT * FROM energy_readings ORDER BY date_time;

SELECT building_id, building_name, SUM(energy_consumption) AS total_energy,
       SUM(electricity_cost) AS total_cost
FROM energy_readings
GROUP BY building_id, building_name;

SELECT * FROM energy_readings
WHERE energy_status = 'abnormal';
