-- =====================================================================
-- Script de creacion inicial de la base de datos
-- Proyecto: Reporte de Baches y Danos Viales (OPTAIV)
--
-- Uso (como superusuario postgres), desde la carpeta del proyecto:
--   psql -U postgres -f backend/scripts/base_datos.sql
--
-- En pgAdmin: ejecuta cada sentencia por separado, seleccionando
-- primero la base de datos "postgres" y luego "baches_db".
-- =====================================================================

-- 1) Crear la base de datos
CREATE DATABASE baches_db;

-- 2) Conectar a ella (solo psql; en pgAdmin cambia de base manualmente)
\c baches_db

-- 3) Activar PostGIS: OBLIGATORIO. El mapa (RF-032 a RF-035) y los
--    barrios (RF-043/RF-044) usan las funciones ST_Contains, ST_IsValid,
--    ST_GeomFromGeoJSON y ST_MakePoint.
CREATE EXTENSION IF NOT EXISTS postgis;

-- 4) Verificacion: debe devolver la version 3.6.x
SELECT postgis_version();
