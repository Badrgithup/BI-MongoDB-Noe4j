# Hassine's Pillar — MongoDB Backup, Restore & Export Demo (Course Ch. 3)
# Demonstrates mongodump, mongorestore, mongoexport, and mongoimport inside Docker.

$ErrorActionPreference = "Stop"
$User = "aml_admin"
$Pass = "aml_secret_2026"
$Db   = "aml_bi"

Write-Host "=== 1. mongodump full database backup ===" -ForegroundColor Cyan
docker exec aml_mongodb mongodump `
  --username $User --password $Pass --authenticationDatabase admin `
  --db $Db --out /backups/dump_latest --gzip

Write-Host "=== 2. mongoexport laundering_cases to JSON & fx_rates to CSV ===" -ForegroundColor Cyan
docker exec aml_mongodb mongoexport `
  --username $User --password $Pass --authenticationDatabase admin `
  --db $Db --collection laundering_cases `
  --out /backups/laundering_cases_export.json

docker exec aml_mongodb mongoexport `
  --username $User --password $Pass --authenticationDatabase admin `
  --db $Db --collection fx_rates --type=csv `
  --fields currency,rate_per_usd,usd_per_unit,is_assumed_rate `
  --out /backups/fx_rates_export.csv

Write-Host "=== 3. mongorestore verification into a separate test DB (aml_bi_restore_test) ===" -ForegroundColor Cyan
docker exec aml_mongodb mongorestore `
  --username $User --password $Pass --authenticationDatabase admin `
  --nsFrom="aml_bi.fx_rates" --nsTo="aml_bi_restore_test.fx_rates" `
  --gzip --drop /backups/dump_latest

docker exec aml_mongodb mongosh -u $User -p $Pass --authenticationDatabase admin --quiet `
  --eval "print('Restored fx_rates count:', db.getSiblingDB('aml_bi_restore_test').fx_rates.countDocuments()); db.getSiblingDB('aml_bi_restore_test').dropDatabase();"

Write-Host "Backup/restore demo complete. Artifacts in ./backups/" -ForegroundColor Green
