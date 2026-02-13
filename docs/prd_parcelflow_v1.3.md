# ParcelFlow PRD (v1.3)

## 1. Overview
ParcelFlow is a SaaS platform for mid-size retailers to manage orders, shipping labels, returns, and warehouse fulfillment. It exposes a public API used by merchants and internal warehouse apps. The system must handle high volume, strict audit trails, and role-based access (merchant admin vs. warehouse ops vs. read-only analysts).

## 2. Goals
- Provide stable APIs to manage orders, shipments, labels, and returns.
- Ensure all actions are auditable and permissioned.
- Support integration with third-party carriers (UPS/FedEx/DHL) and webhooks.
- Provide reliable idempotency and safe retries.

## 3. Non-Goals
- No UI requirements in this PRD.
- No carrier pricing negotiation workflows.

## 4. Users & Roles
- `merchant_admin`: full CRUD on orders, shipments, returns, webhooks; manage API keys.
- `warehouse_ops`: read orders, create shipments, update shipment status.
- `read_only_analyst`: read-only access to orders and shipments.

## 5. Environments
- Base URLs:
  - `https://api.parcelflow.dev/v1`
  - `https://api.parcelflow.staging/v1`
  - `https://api.parcelflow.com/v1`

## 6. Authentication
- API Key auth via `Authorization: Bearer <token>`.
- Keys are scoped per role.
- Each request must include `X-Correlation-Id` (uuid).

## 7. Global Headers
- `Authorization: Bearer <token>`
- `X-Correlation-Id: <uuid>`
- `Content-Type: application/json`

## 8. Core Domains & Features
A) Orders  
B) Shipments & Labels  
C) Returns  
D) Webhooks & Events  
E) Audit Logs

## 9. API Contract

### A) Orders

**POST /orders**  
Create a new order.  
Request body:
```json
{
  "merchantId": "m_123",
  "externalOrderId": "ext-789",
  "items": [
    {"sku":"SKU-1","name":"Tee Shirt","qty":2,"unitPrice":19.99}
  ],
  "shippingAddress": {
    "name":"John Doe",
    "line1":"123 Main St",
    "line2":"Apt 4",
    "city":"Austin",
    "state":"TX",
    "postalCode":"78701",
    "country":"US"
  },
  "currency":"USD"
}
```
Responses:
- `201` created with `orderId`
- `400` validation error
- `409` if `externalOrderId` already exists (idempotency)

**GET /orders/{orderId}**  
Returns order details (including status, totals, items).

**GET /orders**  
Query params:
- `merchantId` (required)
- `status` (optional)
- `createdAfter`, `createdBefore` (optional ISO timestamps)
- Pagination: `limit` (max 100), `cursor`

**PATCH /orders/{orderId}**  
Allow update of `shippingAddress` and `items` only if order is in `CREATED` state.  
Returns `409` if order is in `SHIPPED` or `CANCELLED`.

**POST /orders/{orderId}/cancel**  
Cancels order if not shipped.  
Returns `409` if already shipped.

### B) Shipments & Labels

**POST /shipments**  
Create shipment + generate label.  
Request:
```json
{
  "orderId":"o_123",
  "carrier":"UPS",
  "serviceLevel":"GROUND",
  "package": {"weightOz":16,"lengthIn":10,"widthIn":6,"heightIn":4}
}
```
Responses:
- `201` with `shipmentId`, `labelUrl`
- `422` invalid carrier/serviceLevel
- `409` if shipment already created for order

**GET /shipments/{shipmentId}**  
Returns shipment details, status, tracking number.

**POST /shipments/{shipmentId}/status**  
Update shipment status (warehouse_ops only).  
Allowed: `CREATED`, `PACKED`, `SHIPPED`, `DELIVERED`, `LOST`

### C) Returns

**POST /returns**  
Create return request.  
Request:
```json
{
  "orderId":"o_123",
  "items":[{"sku":"SKU-1","qty":1,"reason":"damaged"}]
}
```
Responses:
- `201` returnId
- `409` if return already exists for order

**GET /returns/{returnId}**  
Return status (REQUESTED, APPROVED, RECEIVED, REFUNDED).

**POST /returns/{returnId}/approve**  
Approve return (merchant_admin only).

### D) Webhooks

**POST /webhooks**  
Create a webhook endpoint.  
Request:
```json
{
  "url":"https://example.com/webhook",
  "events":["order.created","shipment.shipped"]
}
```

**GET /webhooks**  
List webhooks for merchant.

**DELETE /webhooks/{webhookId}**

Events (async):
- `order.created`
- `order.cancelled`
- `shipment.shipped`
- `return.requested`

### E) Audit Logs

**GET /audit-logs**  
Query params: `merchantId`, `actor`, `action`, `createdAfter`, `createdBefore`, `limit`, `cursor`.

## 10. Idempotency & Retries
- All POST endpoints must support `Idempotency-Key` header.
- Safe retries allowed for POST when Idempotency-Key present.
- PATCH/POST status updates are not idempotent unless key provided.

## 11. Rate Limits
- 500 requests/min per API key.
- Exceeding returns `429` with `Retry-After`.

## 12. Error Schema
All error responses:
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Field missing: merchantId",
    "details": [{"field":"merchantId","reason":"required"}]
  }
}
```

## 13. Observability
- All responses include `X-Correlation-Id`.
- 5xx responses include `errorId`.

## 14. Acceptance Criteria
- All endpoints enforce role permissions.
- Orders cannot be modified after shipment.
- Shipments are unique per order.
- Returns are unique per order.
- Webhooks are delivered at least once with retry.
