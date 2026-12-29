# One-Command Reproducible Setup Runner (Hassine's Pillar)
# Runs the entire AML Polyglot BI pipeline end-to-end:
#   Docker Compose -> ETL -> MongoDB Load + Schemas + Aggregations + Indexes -> Neo4j Load + GDS -> Benchmarks -> Pytest

$ErrorActionPreference = "Stop"

Write-Host "=== [1/8] Starting Docker Compose (MongoDB 7, Mongo Express, Neo4j 5 + APOC + GDS) ===" -ForegroundColor Cyan
docker compose up -d

Write-Host "Waiting for MongoDB & Neo4j healthchecks..."
for ($i = 0; $i -lt 40; $i++) {
    $m = docker inspect --format='{{.State.Health.Status}}' aml_mongodb 2>$null
    $n = docker inspect --format='{{.State.Health.Status}}' aml_neo4j 2>$null
    if ($m -eq "healthy" -and $n -eq "healthy") { break }
    Start-Sleep -Seconds 3
}
Write-Host "MongoDB: $m | Neo4j: $n"

if (-not (Test-Path "data\clean\etl_summary.json")) {
    Write-Host "=== [2/8] Running ETL (clean_datasets.py) ===" -ForegroundColor Cyan
    python etl/clean_datasets.py
} else {
    Write-Host "=== [2/8] Skipping ETL (data\clean\etl_summary.json already exists) ===" -ForegroundColor Yellow
}

Write-Host "=== [3/8] Loading MongoDB collections + Time-Series ===" -ForegroundColor Cyan
python etl/load_mongo.py

Write-Host "=== [4/8] Running Bess's MongoDB Schemas, Indexes/Explain, CRUD, and Aggregations ===" -ForegroundColor Cyan
Get-Content mongo/schemas.js -Raw | docker exec -i aml_mongodb mongosh -u aml_admin -p aml_secret_2026 --authenticationDatabase admin aml_bi
Get-Content mongo/indexes_explain.js -Raw | docker exec -i aml_mongodb mongosh -u aml_admin -p aml_secret_2026 --authenticationDatabase admin aml_bi
Get-Content mongo/crud_demo.js -Raw | docker exec -i aml_mongodb mongosh -u aml_admin -p aml_secret_2026 --authenticationDatabase admin aml_bi
Get-Content mongo/aggregations.js -Raw | docker exec -i aml_mongodb mongosh -u aml_admin -p aml_secret_2026 --authenticationDatabase admin aml_bi

Write-Host "=== [5/8] Loading Neo4j Graph via LOAD CSV ===" -ForegroundColor Cyan
python etl/load_neo4j.py

Write-Host "=== [6/8] Running Mouadh's Neo4j GDS Algorithms (PageRank, WCC, Louvain) ===" -ForegroundColor Cyan
Get-Content neo4j/gds_algorithms.cypher -Raw | docker exec -i aml_neo4j cypher-shell -u neo4j -p aml_neo4j_2026

Write-Host "=== [7/8] Running Badr's Polyglot Benchmarks ===" -ForegroundColor Cyan
python benchmarks/run_benchmarks.py

Write-Host "=== [8/8] Running Automated Consistency & API Verification Tests ===" -ForegroundColor Cyan
python -m pytest -v tests/

Write-Host "`nALL DONE! Launch API & Dashboard with:" -ForegroundColor Green
Write-Host "  uvicorn api.main:app --port 8000"
Write-Host "  streamlit run dashboard/app.py"
