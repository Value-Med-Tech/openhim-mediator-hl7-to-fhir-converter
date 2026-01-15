# PowerShell script for end-to-end testing on Windows
# Tests the complete flow: HL7 message -> OpenHIM -> Mediator -> Medplum

$ErrorActionPreference = "Stop"

# Colors for output
function Write-Success { Write-Host $args -ForegroundColor Green }
function Write-Error { Write-Host $args -ForegroundColor Red }
function Write-Warning { Write-Host $args -ForegroundColor Yellow }

# Configuration
$OPENHIM_URL = if ($env:OPENHIM_URL) { $env:OPENHIM_URL } else { "http://localhost:5100" }
$MEDIATOR_URL = if ($env:MEDIATOR_URL) { $env:MEDIATOR_URL } else { "http://localhost:3000" }
$TEST_DIR = "tests"

Write-Warning "Starting End-to-End Test"
Write-Host "=================================="

# Test 1: Check mediator health
Write-Host ""
Write-Warning "Test 1: Checking mediator health..."
try {
    $response = Invoke-WebRequest -Uri "$MEDIATOR_URL/hl7" -Method GET -ErrorAction SilentlyContinue
    Write-Success "✓ Mediator is running"
} catch {
    Write-Error "✗ Mediator is not accessible at $MEDIATOR_URL"
    exit 1
}

# Test 2: Send ORM message through OpenHIM
Write-Host ""
Write-Warning "Test 2: Sending ORM message through OpenHIM..."
$ormFile = Join-Path $TEST_DIR "sample_radiology_orm.hl7"
if (Test-Path $ormFile) {
    try {
        $content = Get-Content $ormFile -Raw
        $response = Invoke-WebRequest -Uri "$OPENHIM_URL/hl7" `
            -Method POST `
            -ContentType "text/plain" `
            -Body $content
        
        if ($response.StatusCode -eq 200) {
            Write-Success "✓ ORM message processed successfully"
            Write-Host "Response: $($response.Content)"
        } else {
            Write-Error "✗ ORM message processing failed"
            Write-Host "Status: $($response.StatusCode)"
            exit 1
        }
    } catch {
        Write-Error "✗ Failed to send ORM message: $_"
        exit 1
    }
} else {
    Write-Error "✗ Test file not found: $ormFile"
    exit 1
}

# Test 3: Send ORU message through OpenHIM
Write-Host ""
Write-Warning "Test 3: Sending ORU message through OpenHIM..."
$oruFile = Join-Path $TEST_DIR "sample_radiology_oru.hl7"
if (Test-Path $oruFile) {
    try {
        $content = Get-Content $oruFile -Raw
        $response = Invoke-WebRequest -Uri "$OPENHIM_URL/hl7" `
            -Method POST `
            -ContentType "text/plain" `
            -Body $content
        
        if ($response.StatusCode -eq 200) {
            Write-Success "✓ ORU message processed successfully"
            Write-Host "Response: $($response.Content)"
        } else {
            Write-Error "✗ ORU message processing failed"
            Write-Host "Status: $($response.StatusCode)"
            exit 1
        }
    } catch {
        Write-Error "✗ Failed to send ORU message: $_"
        exit 1
    }
} else {
    Write-Error "✗ Test file not found: $oruFile"
    exit 1
}

# Test 4: Send message directly to mediator
Write-Host ""
Write-Warning "Test 4: Sending message directly to mediator..."
if (Test-Path $ormFile) {
    try {
        $content = Get-Content $ormFile -Raw
        $response = Invoke-WebRequest -Uri "$MEDIATOR_URL/hl7" `
            -Method POST `
            -ContentType "text/plain" `
            -Body $content
        
        if ($response.StatusCode -eq 200) {
            Write-Success "✓ Direct mediator test successful"
        } else {
            Write-Error "✗ Direct mediator test failed"
            Write-Host "Status: $($response.StatusCode)"
            exit 1
        }
    } catch {
        Write-Error "✗ Failed to send message to mediator: $_"
        exit 1
    }
}

Write-Host ""
Write-Success "=================================="
Write-Success "All End-to-End Tests Passed!"
Write-Success "=================================="

