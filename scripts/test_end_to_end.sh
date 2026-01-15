#!/bin/bash
# End-to-end test script for HL7 to FHIR mediator
# Tests the complete flow: HL7 message -> OpenHIM -> Mediator -> Medplum

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
OPENHIM_URL="${OPENHIM_URL:-http://localhost:5100}"
MEDIATOR_URL="${MEDIATOR_URL:-http://localhost:3000}"
TEST_DIR="tests"

echo -e "${YELLOW}Starting End-to-End Test${NC}"
echo "=================================="

# Test 1: Check mediator health
echo -e "\n${YELLOW}Test 1: Checking mediator health...${NC}"
if curl -f -s "${MEDIATOR_URL}/hl7" > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Mediator is running${NC}"
else
    echo -e "${RED}✗ Mediator is not accessible at ${MEDIATOR_URL}${NC}"
    exit 1
fi

# Test 2: Send ORM message through OpenHIM
echo -e "\n${YELLOW}Test 2: Sending ORM message through OpenHIM...${NC}"
if [ -f "${TEST_DIR}/sample_radiology_orm.hl7" ]; then
    RESPONSE=$(curl -s -X POST "${OPENHIM_URL}/hl7" \
        -H "Content-Type: text/plain" \
        --data-binary "@${TEST_DIR}/sample_radiology_orm.hl7")
    
    if echo "$RESPONSE" | grep -q "Success\|status"; then
        echo -e "${GREEN}✓ ORM message processed successfully${NC}"
        echo "Response: $RESPONSE"
    else
        echo -e "${RED}✗ ORM message processing failed${NC}"
        echo "Response: $RESPONSE"
        exit 1
    fi
else
    echo -e "${RED}✗ Test file not found: ${TEST_DIR}/sample_radiology_orm.hl7${NC}"
    exit 1
fi

# Test 3: Send ORU message through OpenHIM
echo -e "\n${YELLOW}Test 3: Sending ORU message through OpenHIM...${NC}"
if [ -f "${TEST_DIR}/sample_radiology_oru.hl7" ]; then
    RESPONSE=$(curl -s -X POST "${OPENHIM_URL}/hl7" \
        -H "Content-Type: text/plain" \
        --data-binary "@${TEST_DIR}/sample_radiology_oru.hl7")
    
    if echo "$RESPONSE" | grep -q "Success\|status"; then
        echo -e "${GREEN}✓ ORU message processed successfully${NC}"
        echo "Response: $RESPONSE"
    else
        echo -e "${RED}✗ ORU message processing failed${NC}"
        echo "Response: $RESPONSE"
        exit 1
    fi
else
    echo -e "${RED}✗ Test file not found: ${TEST_DIR}/sample_radiology_oru.hl7${NC}"
    exit 1
fi

# Test 4: Send message directly to mediator (bypassing OpenHIM)
echo -e "\n${YELLOW}Test 4: Sending message directly to mediator...${NC}"
if [ -f "${TEST_DIR}/sample_radiology_orm.hl7" ]; then
    RESPONSE=$(curl -s -X POST "${MEDIATOR_URL}/hl7" \
        -H "Content-Type: text/plain" \
        --data-binary "@${TEST_DIR}/sample_radiology_orm.hl7")
    
    if echo "$RESPONSE" | grep -q "Success\|status"; then
        echo -e "${GREEN}✓ Direct mediator test successful${NC}"
    else
        echo -e "${RED}✗ Direct mediator test failed${NC}"
        echo "Response: $RESPONSE"
        exit 1
    fi
fi

echo -e "\n${GREEN}=================================="
echo -e "All End-to-End Tests Passed!${NC}"
echo -e "==================================${NC}"

