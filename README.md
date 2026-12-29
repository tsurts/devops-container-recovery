# დამოკიდებული სერვისის გათიშვისას კონტეინერების აღდგენა

Python Flask API → PostgreSQL (db:5432), კერძო appnet ქსელი.
API: მხოლოდ localhost:8000. DB: host-ზე პორტი არ ქვეყნდება.
db_data named volume ინარჩუნებს მონაცემებს.

## გაშვება და ექსპერიმენტი
საჭიროა Docker Desktop/Engine, Docker Compose v2 და Python 3.
Windows PowerShell: `Copy-Item .env.example .env` (Linux/macOS: `cp .env.example .env`).
შეცვალეთ DB_PASSWORD ადგილობრივი პაროლით. არ ატვირთოთ .env Git-ში.

```
docker compose up --build -d
docker compose ps
docker compose logs --no-color
python test_recovery.py
```

ტესტი წერს რეალურ მტკიცებულებებს evidence/ საქაღალდეში:
საწყისი/გათიშვის/აღდგენის/პროცესის restart სტატუსები და ლოგები,
metrics.json და events.txt. გაზომვები იწყება stop ბრძანების დასრულების
მომენტიდან; readiness-ის აღმოჩენა პერიოდული polling-ით ხდება.
API პროცესის ავარია ტესტირდება ცალკე, DB-ის აღდგენის შემდეგ.
დასრულების შემდეგ: `docker compose down` (არ გამოიყენოთ -v).

## ტექნიკური გადაწყვეტილება
- PostgreSQL-ის pg_isready: interval 5s, timeout 3s, retries 3,
  start_period 15s. ამოწმებს server-ის მზადყოფნას; API health SELECT 1-ს
  იყენებს რეალური DB კავშირის შესამოწმებლად.
- depends_on: service_healthy გამოიყენება საწყისი გაშვებისთვის.
- restart: unless-stopped რეაგირებს პროცესის გაჩერებაზე, არა მხოლოდ unhealthy სტატუსზე.
- API თითო ოპერაციაზე ახალ კავშირს ქმნის; ოთხი მცდელობა, დაყოვნება
  0/1/2/4 წამი, connect timeout 2 წამი და statement timeout 2 წამი.
  წარუმატებლობისას HTTP 503; პაროლები ლოგში არ იწერება.
- PUT idempotent-ია იმავე ID-სა და შინაარსზე; SQL პარამეტრიზებულია.
- DB-ის ხელით start აუცილებელია განზრახ stop-ის შემდეგ. API restart
  საჭირო არ უნდა იყოს. ტესტმა დაადასტურა: API-ის ხელით restart არ დასჭირდა.

## შეზღუდვები
სასწავლო ერთჰოსტიანი გარემო; არ არის HA, production WSGI,
ავტომატური failover, TLS ან დატვირთვის ტესტი. Healthcheck ყველა
შესაძლო აპლიკაციურ მარცხს ვერ ამოიცნობს.
ტესტი ჩატარდა GitHub Actions-ის იზოლირებულ Ubuntu runner-ზე; ადგილობრივ კომპიუტერზე Docker Engine ვერ გაეშვა.

## GitHub Actions (Docker-ის ალტერნატიული გაშვება)
GitHub Actions-ის workflow მდებარეობს `.github/workflows/recovery.yml`-ში და ავტომატურად ეშვება push-ისას.
Actions → Docker recovery test → შესაბამისი run → Artifacts →
recovery-evidence. ჩამოტვირთეთ ZIP, გახსენით metrics.json და events.txt.
Job Summary-ში ასევე გამოჩნდება რეალურად გაზომილი მონაცემები.
Workflow იყენებს დროებით სასწავლო DB კონფიგურაციას, არა production საიდუმლოებებს.
CI Run #2 წარმატებით დასრულდა: https://github.com/tsurts/devops-container-recovery/actions/runs/52460413799

## საცავი
GitHub: https://github.com/tsurts/devops-container-recovery

კლონირება:
```
git clone https://github.com/tsurts/devops-container-recovery.git
cd devops-container-recovery
```


## არქიტექტურის სქემა
```mermaid
flowchart TD
  U[HTTP client / test script] -->|localhost:8000| A[Flask API]
  A -->|appnet, db:5432| D[PostgreSQL 16]
  D -->|data directory| V[(db_data named volume)]
```

## ფაქტობრივი გაზომვები — Run #2 (29.12.2026)
| საზომი | შედეგი |
|---|---:|
| ნორმალური GET | 0.007 წმ |
| DB stop-ის დასრულებიდან პირველი /health 503 | 0.036 წმ |
| DB stop-იდან API unhealthy | 14.614 წმ |
| DB start-იდან healthy | 5.425 წმ |
| DB healthy-დან პირველი წარმატებული GET | 0.008 წმ |
| სატესტო წარუმატებელი მოთხოვნები | 2 |
| API-ის ხელით restart | არა |
| მონაცემის მთლიანობა | იგივე ID და body |
| პროცესის ავარიის restart policy | დადასტურდა |

ნორმალურ მდგომარეობაში ორივე სერვისი healthy იყო; გათიშვისას DB exited და API unhealthy; აღდგენისას ისევ ორივე healthy. /health-ის სწრაფი ჩავარდნა და Docker unhealthy-ის უფრო გვიანი სტატუსი სხვადასხვა საზომია. შედეგები ერთ ექსპერიმენტს ასახავს. 0.5 წმ polling. DB start შესრულდა ოპერატორის ნაბიჯის სიმულაციით; API-ს კავშირი დამოუკიდებლად აღდგა. 
