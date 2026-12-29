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
  საჭირო არ უნდა იყოს. რეალური შედეგი დაადასტურეთ ტესტით.

## შეზღუდვები
სასწავლო ერთჰოსტიანი გარემო; არ არის HA, production WSGI,
ავტომატური failover, TLS ან დატვირთვის ტესტი. Healthcheck ყველა
შესაძლო აპლიკაციურ მარცხს ვერ ამოიცნობს.
Docker ტესტი ამ ფაილების მომზადების გარემოში არ ჩატარებულა.

## GitHub Actions (Docker-ის ალტერნატიული გაშვება)
თუ ადგილობრივ კომპიუტერზე Docker Engine არ მუშაობს, ატვირთეთ პროექტის
ფაილები GitHub-ის ახალი repository-ის root-ში, მათ შორის
`.github/workflows/recovery.yml`. Workflow ავტომატურად გაეშვება push-ისას.
Actions → Docker recovery test → შესაბამისი run → Artifacts →
recovery-evidence. ჩამოტვირთეთ ZIP, გახსენით metrics.json და events.txt.
Job Summary-ში ასევე გამოჩნდება რეალურად გაზომილი მონაცემები.
Workflow იყენებს დროებით სასწავლო DB კონფიგურაციას, არა production საიდუმლოებებს.
CI ჯერ რეალურად არ გაშვებულა; შედეგი მიიღება repository-ზე ატვირთვის შემდეგ.

## საცავი
GitHub: https://github.com/tsurts/devops-container-recovery

კლონირება:
```
git clone https://github.com/tsurts/devops-container-recovery.git
cd devops-container-recovery
```
