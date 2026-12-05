# Printer API Contracts

Base URL: `/`

## Core Endpoints

### Health

- `GET /health`

### Printers (SQLite-backed)

- `GET /api/v1/printers` List printers (includes `is_available`)
- `POST /api/v1/printers` Create printer
- `GET /api/v1/printers/{printer_id}` Get printer
- `PATCH /api/v1/printers/{printer_id}` Update printer (partial)
- `PUT /api/v1/printers/{printer_id}` Replace printer
- `DELETE /api/v1/printers/{printer_id}` Delete printer
- `GET /api/v1/printers/discover?network=192.168.1&port=9100` Network discovery

**Models**

Create (`POST /api/v1/printers`)

```json
{
  "name": "BAR",
  "printer_code": "BAR",
  "host": "192.168.3.162",
  "port": 9100
}
```

Update (`PATCH /api/v1/printers/{printer_id}`) uses the same fields, all optional.

Printer Response (`GET/POST/PATCH/PUT`)

```json
{
  "id": "uuid",
  "name": "BAR",
  "printer_code": "BAR",
  "host": "192.168.3.162",
  "port": 9100,
  "is_available": true
}
```

### UI (no auth)

- `GET /ui/printers` Simple CRUD UI (calls the APIs above)

---

## Printing

API endpoint: `POST /api/v1/initiate-print`

## Base Request Structure

```json
{
  "template_name": "string",
  "printer_code": "string (optional)",
  "printer_id": "string (optional)",
  "metadata": {
    // Template-specific fields
  }
}
```

### Auto-generated Fields (Jakarta time, UTC+7)

If omitted from `metadata`, the service fills:

- `date` as `YYYY-MM-DD`
- `time` as `HH:MM:SS`
- `timestamp` as `DD-MM-YYYY HH:MM AM/PM`

---

## 1. Kitchen Template (`kitchen.txt`)

### Contract

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `order_no` | string | Yes | Order number/ID |
| `table_no` | string | Yes | Table number |
| `customer_name` | string | Yes | Customer name |
| `cashier_name` | string | No | Cashier name printed on ticket |
| `input_by` | string | No | Username/operator who input the order |
| `date` | string | No | Print date (YYYY-MM-DD). Auto-generated if omitted |
| `time` | string | No | Print time (HH:MM:SS). Auto-generated if omitted |
| `items` | array | Yes | Array of order items |
| `items[].name` | string | Yes | Item name (displayed in **bold + double-height**) |
| `items[].qty` | integer | Yes | Item quantity |
| `items[].note` | string | No | Special notes for this item |
| `kitchen_note` | string | No | Special instructions for kitchen |
| `cancel_order` | integer | No | Set to `1` to print bold **CANCELLATION** banner |
| `reprint_count` | integer | No | Reprint sequence number; when > 0 a bold **REPRINT N** banner is printed |

### Example Request

```json
{
  "template_name": "kitchen.txt",
  "printer_code": "KITCHEN",
  "metadata": {
    "order_no": "ORD-20260221-001",
    "table_no": "7",
    "cashier_name": "Siti",
    "input_by": "system",
    "customer_name": "Budi Santoso",
    "items": [
      {"name": "Nasi Goreng Special", "qty": 2, "note": "Pedas sedang, tanpa terasi"},
      {"name": "Sate Ayam (10 tusuk)", "qty": 1},
      {"name": "Es Teh Manis", "qty": 2}
    ],
    "kitchen_note": "Nasi goreng: pedas sedang\nSate: matang sempurna",
    "reprint_count": 2
  }
}
```

---

## 2. Checker Template (`checker.txt`)

### Contract

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `order_no` | string | Yes | Order number/ID |
| `table_no` | string | Yes | Table number |
| `pax_count` | integer | No | Number of guests |
| `customer_name` | string | Yes | Customer name |
| `cashier_name` | string | No | Cashier name printed on ticket |
| `input_by` | string | No | Username/operator who input the order |
| `date` | string | No | Print date (YYYY-MM-DD). Auto-generated if omitted |
| `time` | string | No | Print time (HH:MM:SS). Auto-generated if omitted |
| `items` | array | Yes | Array of order items |
| `items[].name` | string | Yes | Item name (displayed in **bold + double-height**) |
| `items[].qty` | integer | Yes | Item quantity |
| `items[].note` | string | No | Special notes for this item |
| `checker_note` | string | No | Special instructions for checker/waiter |
| `cancel_order` | integer | No | Set to `1` to print bold **CANCELLATION** banner |
| `reprint_count` | integer | No | Reprint sequence number; when > 0 a bold **REPRINT N** banner is printed |

### Example Request

```json
{
  "template_name": "checker.txt",
  "printer_code": "CHECKER",
  "metadata": {
    "order_no": "ORD-20260221-001",
    "table_no": "7",
    "cashier_name": "Siti",
    "input_by": "system",
    "customer_name": "Budi Santoso",
    "items": [
      {"name": "Nasi Goreng Special", "qty": 2, "note": "Pedas sedang, tanpa terasi"},
      {"name": "Sate Ayam (10 tusuk)", "qty": 1},
      {"name": "Es Teh Manis", "qty": 2}
    ],
    "checker_note": "Customer allergic to peanuts",
    "reprint_count": 2
  }
}
```

---

## 2b. Table Checker Template (`table_checker.txt`)

### Contract

| Field | Type | Required | Description |
|-------|------|----------|--------------|
| `order_no` | string | Yes | Order number/ID |
| `table_no` | string | Yes | Table number |
| `pax_count` | integer | No | Number of guests |
| `customer_name` | string | Yes | Customer name |
| `cashier_name` | string | No | Cashier name printed on ticket |
| `input_by` | string | No | Username/operator who input the order |
| `date` | string | No | Print date (YYYY-MM-DD). Auto-generated if omitted |
| `time` | string | No | Print time (HH:MM:SS). Auto-generated if omitted |
| `items` | array | Yes | Array of order items |
| `items[].name` | string | Yes | Item name (displayed in **bold + double-size**) |
| `items[].qty` | integer | Yes | Item quantity |
| `items[].note` | string | No | Special notes for this item |
| `checker_note` | string | No | Special instructions for checker/waiter |
| `cancel_order` | integer | No | Set to `1` to print bold **CANCELLATION** banner |
| `reprint_count` | integer | No | Reprint sequence number; when > 0 a bold **REPRINT N** banner is printed |

### Example Request

```json
{
  "template_name": "table_checker.txt",
  "printer_code": "CHECKER",
  "metadata": {
    "order_no": "ORD-20260221-001",
    "table_no": "7",
    "pax_count": 4,
    "cashier_name": "Siti",
    "input_by": "system",
    "customer_name": "Budi Santoso",
    "items": [
      {"name": "Nasi Goreng Special", "qty": 2, "note": "Pedas sedang"},
      {"name": "Es Teh Manis", "qty": 2}
    ],
    "checker_note": "",
    "reprint_count": 1
  }
}
```

---

## 2c. Kitchen Checker Template (`kitchen_checker.txt`)

### Contract

| Field | Type | Required | Description |
|-------|------|----------|--------------|
| `order_no` | string | Yes | Order number/ID |
| `table_no` | string | Yes | Table number |
| `customer_name` | string | Yes | Customer name |
| `date` | string | No | Print date (YYYY-MM-DD). Auto-generated if omitted |
| `time` | string | No | Print time (HH:MM:SS). Auto-generated if omitted |
| `items` | array | Yes | Array of order items |
| `items[].name` | string | Yes | Item name (displayed in **bold + double-size**) |
| `items[].qty` | integer | Yes | Item quantity |
| `items[].note` | string | No | Special notes for this item |
| `kitchen_note` | string | No | Special instructions for kitchen |
| `cancel_order` | integer | No | Set to `1` to print bold **CANCELLATION** banner |
| `reprint_count` | integer | No | Reprint sequence number; when > 0 a bold **REPRINT N** banner is printed |

### Example Request

```json
{
  "template_name": "kitchen_checker.txt",
  "printer_code": "KITCHEN",
  "metadata": {
    "order_no": "ORD-20260221-001",
    "table_no": "7",
    "customer_name": "Budi Santoso",
    "items": [
      {"name": "Nasi Goreng Special", "qty": 2, "note": "Pedas sedang"},
      {"name": "Sate Ayam", "qty": 1}
    ],
    "kitchen_note": "Matang sempurna",
    "reprint_count": 1
  }
}
```

---

## 3. Receipt Template (`receipt.txt`)

### Contract

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `store_name` | string | Yes | Restaurant/store name |
| `address_line_1` | string | Yes | First line of address |
| `address_line_2` | string | No | Second line of address |
| `city_line` | string | Yes | City and postal code |
| `npwp` | string | Yes | Tax ID number (NPWP) |
| `phone` | string | Yes | Contact phone number |
| `email` | string | Yes | Contact email |
| `tagline` | string | No | Store tagline/slogan |
| `date` | string | No | Transaction date (YYYY-MM-DD). Auto-generated if omitted |
| `time` | string | No | Transaction time (HH:MM:SS). Auto-generated if omitted |
| `invoice_no` | string | Yes | Invoice/receipt number |
| `customer_name` | string | No | Customer name (printed on receipt) |
| `cashier_label` | string | Yes | Cashier name (e.g., "Kasir: Alice") |
| `items` | array | Yes | Array of purchased items |
| `items[].prefix` | string | Yes | Item number prefix (e.g., "1.") |
| `items[].name` | string | Yes | Item name (will be displayed in bold) |
| `items[].qty` | integer | Yes | Item quantity |
| `items[].price` | string | Yes | Item total price (formatted) |
| `items[].note` | string | No | Special notes for this item |
| `total` | string | Yes | Grand total (formatted with Rp) |
| `tax` | string | Yes | Tax amount (formatted with Rp) |
| `cash` | string | Yes | Cash received (formatted with Rp) |
| `change` | string | Yes | Change returned (formatted with Rp) |
| `total_items` | integer | Yes | Total number of item types |
| `total_qty` | integer | Yes | Total quantity of all items |
| `points` | integer | Yes | Loyalty points earned |
| `reprint_count` | integer | No | Reprint sequence number; when > 0 a bold **REPRINT N** banner is printed after the header |

### Example Request

```json
{
  "template_name": "receipt.txt",
  "printer_code": "BAR",
  "metadata": {
    "store_name": "ANEKA Restoran",
    "address_line_1": "Jl. Sudirman No. 123",
    "address_line_2": "Kelurahan Senayan",
    "city_line": "Jakarta Selatan, DKI Jakarta 12190",
    "npwp": "01.234.567.8-901.000",
    "phone": "+62 21 5551234",
    "email": "info@anekarestoran.com",
    "tagline": "Authentic Indonesian Cuisine",
    "date": "2026-02-21",
    "time": "15:45:30",
    "invoice_no": "INV-2026-0221-0123",
    "cashier_label": "Kasir: Siti",
    "reprint_count": 2,
    "items": [
      {
        "prefix": "1.",
        "name": "Nasi Goreng Special",
        "qty": 2,
        "price": "Rp 90.000",
        "note": "Pedas sedang, tanpa terasi"
      },
      {
        "prefix": "2.",
        "name": "Es Teh Manis",
        "qty": 2,
        "price": "Rp 10.000"
      }
    ],
    "total": "Rp 100.000",
    "tax": "Rp 10.000",
    "cash": "Rp 150.000",
    "change": "Rp 40.000",
    "total_items": 2,
    "total_qty": 4,
    "points": 100
  }
}
```

---

## 4. CloseBill Template (`closebill.txt`)

### Contract

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `store_name` | string | No | Restaurant/store name (defaults to "ANEKA Restoran") |
| `instagram` | string | No | Instagram handle shown as `[IG] ...` |
| `whatsapp` | string | No | WhatsApp number shown as `[WA] ...` |
| `city_line` | string | Yes | City line |
| `phone` | string | Yes | Contact phone number |
| `date` | string | No | Transaction date (YYYY-MM-DD). Auto-generated if omitted |
| `time` | string | No | Transaction time (HH:MM:SS). Auto-generated if omitted |
| `bill_no` | string | Yes | Bill number |
| `table_no` | string | Yes | Table number |
| `pax_count` | integer | No | Number of guests |
| `customer_name` | string | No | Customer name |
| `cashier_name` | string | No | Cashier name |
| `input_by` | string | No | Username/operator who created the bill |
| `items` | array | Yes | Array of purchased items |
| `items[].name` | string | Yes | Item name (bold) |
| `items[].qty` | integer | Yes | Item quantity |
| `items[].price` | string | Yes | Item line total (formatted) |
| `items[].note` | string | No | Item note |
| `subtotal` | string | Yes | Subtotal (formatted) |
| `discount` | string | No | Discount amount (formatted) |
| `discount_prct` | number | No | Discount percent |
| `service_charge_amount` | string | No | Service charge amount (formatted) |
| `service_charge_prct` | number | No | Service charge percent (optional metadata; not required for rendering) |
| `tax` | string | Yes | PB1 / tax amount (formatted) |
| `total` | string | Yes | Grand total (formatted) |
| `payments` | array | No | Payment breakdown; if omitted, payment rows are not printed |
| `payments[].type` | string | Yes | Payment type |
| `payments[].amount` | string | Yes | Payment amount (formatted) |
| `total_payment` | string | No | Total paid (formatted; required if `payments` is present) |
| `change` | string | No | Change (formatted; required if `payments` is present) |
| `tagline` | string | No | Centered footer line |
| `reprint_count` | integer | No | When > 0, prints bold **REPRINT N** banner |

### Example Request

```json
{
  "template_name": "closebill.txt",
  "printer_code": "BAR",
  "metadata": {
    "store_name": "ANEKA Restoran",
    "instagram": "@anekasari",
    "whatsapp": "+62 812-0000-0000",
    "city_line": "Jakarta Selatan, DKI Jakarta 12190",
    "phone": "+62 21 5551234",
    "date": "2026-02-21",
    "time": "20:15:30",
    "bill_no": "BILL-2026-0221-0089",
    "table_no": "12",
    "pax_count": 4,
    "customer_name": "Budi Santoso",
    "cashier_name": "Siti",
    "input_by": "system",
    "items": [
      {
        "name": "Nasi Goreng Special",
        "qty": 2,
        "price": "Rp 90.000",
        "note": "Pedas sedang, tanpa terasi"
      },
      {
        "name": "Es Teh Manis",
        "qty": 3,
        "price": "Rp 15.000"
      }
    ],
    "subtotal": "Rp 105.000",
    "service_charge_amount": "Rp 5.250",
    "service_charge_prct": 5,
    "tax": "Rp 10.500",
    "discount": "Rp 5.000",
    "discount_prct": 10,
    "total": "Rp 115.750",
    "payments": [
      {"type": "Cash", "amount": "Rp 60.500"},
      {"type": "Card (Visa)", "amount": "Rp 50.000"}
    ],
    "total_payment": "Rp 110.500",
    "change": "Rp 0",
    "tagline": "Terima Kasih",
    "reprint_count": 2
  }
}
```

---

## 4b. Order Invoice Template (`order_invoice.txt`)

Printed by the waiter for the customer **before payment**. It renders the exact `closebill.txt`
layout, then a footer with **Print By** and a timestamp, and always ends with a bold,
double-size **NOT PAID** banner. The caller does not need to set a flag for the banner.

### Contract

Accepts every field of the [CloseBill contract](#4-closebill-template-closebilltxt), plus:

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `print_by` | string | Yes | Logged-in user who printed the invoice, shown as `Print By : ...` in the footer |
| `timestamp` | string | No | Printed footer timestamp; if omitted, auto-generated in UTC+7 |

`input_by` is the user who entered the order and can differ from `print_by`. Unlike `closebill.txt`,
the `Input By :` line is hidden when `input_by` is missing or empty.

`payments`, `total_payment` and `change` are ignored. An unpaid order never prints payment rows.

### Example Request

```json
{
  "template_name": "order_invoice.txt",
  "printer_code": "BAR",
  "metadata": {
    "store_name": "ANEKA Restoran",
    "bill_no": "BILL-2026-0221-0089",
    "table_no": "12",
    "pax_count": 4,
    "customer_name": "Budi Santoso",
    "cashier_name": "Siti",
    "input_by": "ANDI",
    "items": [
      {"name": "Nasi Goreng Special", "qty": 2, "price": "Rp 90.000"},
      {"name": "Es Teh Manis", "qty": 3, "price": "Rp 15.000"}
    ],
    "subtotal": "Rp 105.000",
    "service_charge_amount": "Rp 5.250",
    "tax": "Rp 10.500",
    "total": "Rp 120.750",
    "tagline": "Terima Kasih",
    "print_by": "SITI"
  }
}
```

---

## 5. Invoice Template (`invoice.txt`)

### Contract

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `store_name` | string | Yes | Business name |
| `address_line_1` | string | Yes | First line of business address |
| `address_line_2` | string | No | Second line of business address |
| `city_line` | string | Yes | City and postal code |
| `npwp` | string | Yes | Tax ID number (NPWP) |
| `phone` | string | Yes | Contact phone number |
| `email` | string | Yes | Contact email |
| `website` | string | No | Company website |
| `invoice_no` | string | Yes | Invoice number |
| `date` | string | No | Invoice date (YYYY-MM-DD). Auto-generated if omitted |
| `time` | string | No | Invoice time (HH:MM:SS). Auto-generated if omitted |
| `due_date` | string | No | Payment due date (YYYY-MM-DD) |
| `customer_name` | string | Yes | Customer/company name |
| `customer_address` | string | No | Customer address |
| `customer_phone` | string | No | Customer phone number |
| `cashier_name` | string | No | Cashier name printed on invoice |
| `input_by` | string | No | Username/operator who created the invoice |
| `items` | array | Yes | Array of invoice line items |
| `items[].no` | string | Yes | Item sequence number |
| `items[].name` | string | Yes | Item/service description (will be displayed in bold) |
| `items[].qty` | integer | Yes | Quantity |
| `items[].unit_price` | string | Yes | Price per unit (formatted with Rp) |
| `items[].discount` | string | No | Discount per item (formatted with Rp) |
| `items[].note` | string | No | Special notes for this item |
| `items[].amount` | string | Yes | Line total (formatted with Rp) |
| `subtotal` | string | Yes | Subtotal before Tax (formatted with Rp) |
| `discount` | string | No | Total discount (formatted with Rp) |
| `tax_rate` | string | No | Tax percentage (e.g., "11") |
| `tax` | string | Yes | Tax amount (formatted with Rp) |
| `service_charge` | string | No | Service charge (formatted with Rp) |
| `total` | string | Yes | Grand total (formatted with Rp) |
| `payment_status` | string | No | Payment status (e.g., "PAID", "UNPAID", "PARTIAL") |
| `payment_method` | string | No | Payment method used |
| `notes` | string | No | Additional notes/terms |
| `tagline` | string | No | Company tagline/slogan |

### Example Request

```json
{
  "template_name": "invoice.txt",
  "printer_code": "RECEIPT",
  "metadata": {
    "store_name": "ANEKA Catering Services",
    "address_line_1": "Jl. Gatot Subroto No. 88",
    "address_line_2": "Kuningan",
    "city_line": "Jakarta Selatan 12950",
    "npwp": "03.456.789.0-123.000",
    "phone": "+62 21 5558888",
    "email": "invoice@anekacatering.com",
    "website": "www.anekacatering.com",
    "invoice_no": "INV-2026-0221-0456",
    "date": "2026-02-21",
    "time": "10:00:00",
    "due_date": "2026-03-07",
    "customer_name": "PT. Maju Bersama",
    "customer_address": "Jl. Thamrin No. 45, Jakarta",
    "customer_phone": "+62 21 3334444",
    "cashier_name": "Siti",
    "input_by": "system",
    "items": [
      {
        "no": "1",
        "name": "Paket Nasi Box (50 pax)",
        "qty": 50,
        "unit_price": "Rp 35.000",
        "amount": "Rp 1.750.000",
        "note": "Termasuk nasi putih, ayam goreng, sayur"
      },
      {
        "no": "2",
        "name": "Snack Box (50 pax)",
        "qty": 50,
        "unit_price": "Rp 25.000",
        "amount": "Rp 1.250.000"
      }
    ],
    "subtotal": "Rp 3.000.000",
    "tax_rate": "11",
    "tax": "Rp 330.000",
    "service_charge": "Rp 150.000",
    "total": "Rp 3.480.000",
    "payment_status": "UNPAID",
    "payment_method": "Bank Transfer",
    "notes": "Pembayaran melalui transfer bank\nBank BCA No: 1234567890\na.n. PT Aneka Catering",
    "tagline": "Quality Catering Services"
  }
}
```

---

    ## 7. Close Cashier Template (`close_cashier.txt`)

    Daily cashier closing summary for 40-column thermal printers.

    ### Contract

    | Field | Type | Required | Description |
    |-------|------|----------|-------------|
    | `cashier_name` | string | Yes | Name of the closing cashier ("Closing Kasir") |
    | `cashier_no` | string | Yes | Cashier/session number ("No. Kasir") |
    | `close_date` | string | Yes | Closing date (DD-MM-YYYY) |
    | `close_time` | string | Yes | Closing time (HH:MM:SS) |
    | `sales_total` | string | Yes | Total sales amount (formatted with Rp) |
    | `total_dp` | string | No | Total DP amount (formatted with Rp) |
    | `grand_total` | string | No | Grand total amount (formatted with Rp); if omitted, `sales_total` is reused |
    | `tunai` | string | Yes | Cash payments total (formatted with Rp) |
    | `credit` | string | Yes | Credit card payments total (formatted with Rp) |
    | `debit` | string | Yes | Debit card payments total (formatted with Rp) |
    | `qris` | string | Yes | QRIS / e-wallet payments total (formatted with Rp) |
    | `opening_balance` | string | Yes | Opening cash drawer balance ("Modal POS") |
    | `change` | string | Yes | Cash taken out/withdrawn ("Penarikan Tunai") |
    | `closing_balance` | string | Yes | Final cash drawer balance ("Saldo Akhir") |
    | `printby` | string | Yes | Name printed in footer ("Print By ...") |
    | `timestamp` | string | No | Printed footer timestamp; if omitted, auto-generated in UTC+7 |

    ### Example Request

    ```json
    {
      "template_name": "close_cashier.txt",
      "printer_code": "BAR",
      "metadata": {
        "cashier_name": "HANA",
        "cashier_no": "S5K202603060001",
        "close_date": "06-03-2026",
        "close_time": "16:46:03",
        "sales_total": "Rp 16.590.450",
        "total_dp": "Rp 0",
        "grand_total": "Rp 16.590.450",
        "tunai": "Rp 5.640.950",
        "credit": "Rp 0",
        "debit": "Rp 10.949.500",
        "qris": "Rp 0",
        "opening_balance": "Rp 630.000",
        "change": "Rp 0",
        "closing_balance": "Rp 5.640.950",
        "printby": "HANA"
      }
    }
    ```

    ---

## 6. Bar Template (`bar.txt`)

### Contract

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `order_no` | string | Yes | Order number/ID |
| `table_no` | string | Yes | Table number |
| `customer_name` | string | Yes | Customer name |
| `cashier_name` | string | No | Cashier name |
| `input_by` | string | No | Username/operator who input the order |
| `date` | string | No | Print date (YYYY-MM-DD). Auto-generated if omitted |
| `time` | string | No | Print time (HH:MM:SS). Auto-generated if omitted |
| `items` | array | Yes | Array of items |
| `items[].name` | string | Yes | Item name (double-size) |
| `items[].qty` | integer | Yes | Item quantity |
| `items[].note` | string | No | Item note |
| `checker_note` | string | No | Special instructions |
| `cancel_order` | integer | No | Set to `1` to print bold **CANCELLATION** banner |

### Example Request

```json
{
  "template_name": "bar.txt",
  "printer_code": "BAR",
  "metadata": {
    "order_no": "ORD-20260221-001",
    "table_no": "7",
    "customer_name": "Budi Santoso",
    "cashier_name": "Siti",
    "input_by": "system",
    "items": [
      {
        "name": "Es Teh Manis",
        "qty": 2,
        "note": "Less sugar"
      },
      {
        "name": "Lemon Tea",
        "qty": 1
      }
    ],
    "checker_note": ""
  }
}
```

---

## 7. Move Item Template (`move_item.txt`)

Printed when an order — or part of it — is moved from one table to another. One
receipt represents one move transaction (single source table → single target
table). To move items to several tables, send one request per target table.

### Contract

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `move_no` | string | No | Move transaction reference; printed when present |
| `order_no` | string | Yes | Source order number/ID |
| `to_order_no` | string | No | Target order number, when the move creates/joins a different order |
| `from_table_no` | string | Yes | Source table number (printed **bold + double-size**) |
| `to_table_no` | string | Yes | Destination table number (printed **bold + double-size**) |
| `from_pax` | integer | No | Guest count remaining on the source table |
| `to_pax` | integer | No | Guest count on the destination table |
| `customer_name` | string | Yes | Customer name |
| `cashier_name` | string | No | Cashier name printed on ticket |
| `input_by` | string | No | Username/operator who input the move |
| `moved_by` | string | No | Waiter/staff who physically moved the order |
| `date` | string | No | Print date (YYYY-MM-DD). Auto-generated if omitted |
| `time` | string | No | Print time (HH:MM:SS). Auto-generated if omitted |
| `items` | array | Yes | Items being moved. For a full-order move, send the complete item list |
| `items[].name` | string | Yes | Item name (displayed in **bold + double-size**) |
| `items[].qty` | integer | Yes | Quantity moved (may be less than the ordered qty for a partial move) |
| `items[].note` | string | No | Special notes for this item |
| `move_reason` | string | No | Why the order was moved; section omitted when empty |
| `move_note` | string | No | Free-text note for staff; section omitted when empty |
| `move_all` | integer | No | Set to `1` to print the bold **FULL ORDER MOVE** banner |
| `cancel_move` | integer | No | Set to `1` to print the bold **MOVE CANCELLED** banner (reverting a move) |
| `reprint_count` | integer | No | Reprint sequence number; when > 0 a bold **REPRINT N** banner is printed |

Notes:

- `move_all` is a display flag only — `items` is still required and is what gets
  printed. Set it to `1` when the whole order moved so staff see it at a glance.
- `cancel_move` and `move_all` are independent and may both be set (a cancelled
  full-order move).
- Print to the checker/waiter printer, and additionally to `KITCHEN`/`BAR` when
  those stations need to know the table changed for in-progress items.

### Example Request

```json
{
  "template_name": "move_item.txt",
  "printer_code": "CHECKER",
  "metadata": {
    "move_no": "MV-20260221-004",
    "order_no": "ORD-20260221-001",
    "to_order_no": "ORD-20260221-019",
    "from_table_no": "7",
    "to_table_no": "12",
    "from_pax": 4,
    "to_pax": 6,
    "customer_name": "Budi Santoso",
    "cashier_name": "Siti",
    "input_by": "system",
    "moved_by": "Andi",
    "items": [
      {"name": "Nasi Goreng Special", "qty": 2, "note": "Pedas sedang"},
      {"name": "Es Teh Manis", "qty": 2}
    ],
    "move_reason": "Guest requested a bigger table",
    "move_note": "Merged with existing order on table 12",
    "move_all": 1,
    "reprint_count": 0
  }
}
```

---

## Batch Printing (`/api/v1/initiate-print-batch`)

Use this instead of one `initiate-print` call per slip. A kitchen order that used
to cost one request per bar item, one per hot item, one per cold item plus the
checkers now costs **one request**, and one TCP connection per physical printer.

`POST /api/v1/initiate-print-batch`

```json
{
  "jobs": [
    {
      "template_name": "kitchen.txt",
      "printer_code": "HOT_KITCHEN",
      "ref": "hot",
      "tickets": [
        { "order_no": "SO-1", "table_no": "7", "customer_name": "Budi",
          "items": [{ "name": "Nasi Goreng", "qty": 2 }] },
        { "order_no": "SO-1", "table_no": "7", "customer_name": "Budi",
          "items": [{ "name": "Sate Ayam", "qty": 1 }] }
      ]
    },
    {
      "template_name": "bar.txt",
      "printer_code": "BAR",
      "ref": "bar",
      "tickets": [ { "order_no": "SO-1", "table_no": "7", "customer_name": "Budi",
                     "items": [{ "name": "Es Teh", "qty": 2 }] } ]
    }
  ]
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `jobs` | array (1-20) | Yes | One entry per template + printer |
| `jobs[].template_name` | string | Yes | Template file name, e.g. `kitchen.txt` |
| `jobs[].tickets` | array (1-100) | Yes | One metadata object per slip. Same fields as the template's single-print contract |
| `jobs[].printer_code` / `printer_id` | string | No | Target printer. If both are omitted the job is rendered as a preview and nothing is sent |
| `jobs[].ref` | string | No | Your label for the job, echoed back in `results[].ref` |

### How it is processed

1. **Validate whole, print nothing on error.** Every ticket of every job is rendered
   with Jinja2 first. A bad template, a bad ticket or an unknown printer answers
   `400` (the message names `jobs[i]` and the ticket) and **nothing is sent**.
2. **Combine.** The rendered tickets of a job are joined into one buffer. Each ticket
   keeps its own init, feed and cut, so **one slip still comes out per ticket**. The
   bytes are identical to sending the tickets one by one.
3. **One delivery per physical device.** Jobs that resolve to the same `host:port`
   (for example `COLD_KITCHEN` and `KITCHEN_CHECKER`) are joined again, in request
   order, and sent on a single connection. Different devices print in parallel.

### Response

Always the same body; the HTTP status summarises it.

```json
{
  "success": false,
  "message": "1 of 2 jobs failed to print.",
  "results": [
    { "index": 0, "ref": "hot", "job_id": "uuid", "template_name": "kitchen.txt",
      "tickets": 2, "printer_id": "uuid", "printer_code": "HOT_KITCHEN",
      "status": "printed", "message": "", "html_preview": null },
    { "index": 1, "ref": "bar", "job_id": "uuid", "template_name": "bar.txt",
      "tickets": 1, "printer_id": "uuid", "printer_code": "BAR",
      "status": "failed", "message": "Failed to send data to printer.", "html_preview": null }
  ]
}
```

| `results[].status` | Meaning | Caller should |
|--------------------|---------|---------------|
| `printed` | The printer accepted every ticket of the job | Nothing |
| `retrying` | Dropped before reaching the printer (backlog full, or it waited too long). The API is resending it in the background. **Not printed yet** | Nothing. **Do not resend it**, or it prints twice |
| `not_printed` | Dropped and the API could not take it over (soft retry off, or too many waiting). **Guaranteed not printed** | Retry just this job (safe, no duplicate) |
| `failed` | The printer rejected the job or was unreachable. Some slips may have printed | Alert staff. Do not blindly retry |
| `preview` | No printer was requested; nothing was sent | Nothing |

| HTTP | When |
|------|------|
| `200` | Every job is `printed` (or `preview`) |
| `400` | Validation failed; nothing was sent. Body is `{"detail": "..."}` |
| `422` | Body shape or size limit violated (0 jobs, over 20 jobs, over 100 tickets) |
| `202` | No job failed or is `not_printed`, but some are `retrying`. The API owns them now; `success` is `true` |
| `500` | At least one job is `failed` |
| `503` | No job failed, but some are `not_printed`. Retry those after `Retry-After` |

Precedence is `failed` (500), then `not_printed` (503), then `retrying` (202), so
a `500` or `503` can still contain `retrying` jobs: read `results[].status` to
decide what to resend, and leave `retrying` jobs alone.

### Soft retry

Jobs that were dropped **before reaching the printer** are resent by the API
instead of being bounced back to the caller. Because they never reached the
wire, resending cannot duplicate a slip. A job that started sending and failed
may be a partial slip, so it is reported as `failed` once and **never resent**.

- Retries run in the background with growing delays (`PRINTER_PRINT_SOFT_RETRY_DELAYS`,
  default `5,15,45` seconds, so up to 3 retries over about a minute).
- A job still unprinted after the last retry is written to the failure log as
  `soft_retry_exhausted`. A retry that started sending and failed is logged as
  `soft_retry_failed` and not resent. Jobs still waiting when the service stops
  are logged as `soft_retry_cancelled`.
- Retries are held in memory, so a restart loses the ones still waiting.
- At most `PRINTER_PRINT_SOFT_RETRY_MAX_PENDING` jobs wait at once (default 50).
  Past that the job is `not_printed` and the caller keeps its own retry.
- A retried job prints after anything queued in the meantime, so it can come
  out of order.
- `PRINTER_PRINT_SOFT_RETRY_ENABLED=false` (or an empty delay list) turns it
  off and restores the plain `not_printed` / `503` behaviour.
- Applies to `/initiate-print-batch` only. `/initiate-print` is unchanged.

---

## Response Format

### Success Response

```json
{
  "success": true,
  "message": "Print job sent to printer.",
  "job_id": "uuid-string",
  "html_preview": null,
  "printer_id": "uuid-string"
}
```

### Preview Response (No Printer Specified)

```json
{
  "success": true,
  "message": "Rendered successfully; no printer specified.",
  "job_id": "uuid-string",
  "html_preview": "rendered template content...",
  "printer_id": null
}
```

### Error Response

```json
{
  "success": false,
  "message": "Error description",
  "job_id": "uuid-string",
  "html_preview": "rendered content (if applicable)",
  "printer_id": null
}
```

### Status Codes

| Code | Meaning | Caller should |
|------|---------|---------------|
| `200` | Bytes were accepted by the printer | Nothing |
| `400` | Bad template, unknown printer, or malformed metadata | Fix the request; retrying will not help |
| `500` | Printer rejected the job or was unreachable after retries | Alert staff; the printer is likely offline or out of paper |
| `503` | Printer backlog is full, or the job did not reach the printer within the wait budget | Retry after the `Retry-After` header (seconds) |

A `503` is **safe to retry**: it is only returned when the job is still queued and
can be dropped before reaching the printer, so it will not produce a duplicate
receipt. Once a job starts sending, the request waits for the true outcome and
answers `200` or `500` rather than `503`.

---

## Print Dispatch and Rate Limiting

A thermal printer accepts **one TCP connection at a time** and needs roughly
0.5-1s per receipt. The API therefore gives each **physical printer** its own
bounded queue and a single worker that delivers jobs one after another. Different
printers drain in parallel, so total throughput scales with the number of
printers, not with request concurrency against one of them.

The queue is keyed by the device address (`host:port`), **not** by printer code
or id. Several codes can share one device (for example `COLD_KITCHEN`,
`KITCHEN_1` and `KITCHEN_CHECKER` all print on `192.168.3.164`); they share one
queue, so two codes never open parallel connections to the same printer.

A sliding-window limiter paces each worker. The window is a true sliding window
(trailing timestamps, monotonic clock), so it cannot pass 2x the limit across a
boundary the way a fixed window can.

`GET /api/v1/print-queue` reports the current backlog per device (`host:port`):

```json
{ "192.168.3.164:9100": { "queued": 3, "max_depth": 20 } }
```

### Tuning

All knobs are environment variables with the `PRINTER_` prefix:

| Variable | Default | Purpose |
|----------|---------|---------|
| `PRINTER_PRINT_RATE_LIMIT` | `4` | Jobs granted per printer per window |
| `PRINTER_PRINT_RATE_WINDOW_SECONDS` | `1.0` | Sliding window length |
| `PRINTER_PRINT_MAX_QUEUE_DEPTH` | `20` | Backlog per printer before shedding with 503 |
| `PRINTER_PRINT_WAIT_TIMEOUT_SECONDS` | `5.0` | How long a caller waits before a 503 |
| `PRINTER_PRINT_CONNECT_TIMEOUT_SECONDS` | `3.0` | TCP connect budget |
| `PRINTER_PRINT_SEND_TIMEOUT_SECONDS` | `5.0` | Write budget once connected |
| `PRINTER_PRINT_MAX_ATTEMPTS` | `2` | Delivery attempts per job |
| `PRINTER_PRINT_RETRY_DELAY_SECONDS` | `0.5` | Pause between attempts |

Keep `PRINT_MAX_QUEUE_DEPTH` near `PRINT_RATE_LIMIT * PRINT_WAIT_TIMEOUT_SECONDS`.
A deeper queue buys no throughput — a job queued beyond that point cannot be
reached before its caller's wait budget expires — and rejecting on arrival
returns the 503 in milliseconds instead of after the full timeout.

---

## Notes

- **Rupiah Formatting**: All price fields should be pre-formatted as strings with "Rp" prefix and thousand separators (e.g., "Rp 1.250.000")
- **Dates/Times**: If `date`/`time` are not provided, they are auto-generated in Jakarta time (UTC+7)
- **Printer Selection**: Use either `printer_code` (configured in YAML) or `printer_id` (from API). If both omitted, returns preview only
- **Prefer the batch endpoint** when one user action prints several slips (an order, a table move). See [Batch Printing](#batch-printing-apiv1initiate-print-batch)
- **Template Extensions**: Always include `.txt` extension in `template_name` (e.g., "receipt.txt", not "receipt")
- **Line Width**: Templates are formatted for 40-column thermal printers
- **Text Formatting**:
  - Item names are displayed in **bold** text
  - Some templates use **double-size / double-height** ESC/POS commands for emphasis
- **Item Notes**: All templates support optional `note` field at item level for special instructions
- **Template Set**: See `receipt_templates/*.txt` for the current list of templates
