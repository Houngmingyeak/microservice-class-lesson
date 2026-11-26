-- Enable Database Supplemental Logging for Debezium CDC LogMiner
CONNECT sys/oracle AS SYSDBA;

-- Enable minimal supplemental logging
ALTER DATABASE ADD SUPPLEMENTAL LOG DATA;

-- Enable primary key / unique index supplemental logging
ALTER DATABASE ADD SUPPLEMENTAL LOG DATA (ALL) COLUMNS;

EXIT;
