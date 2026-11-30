# AGENTS.md: calculator

## Proyek

Kalkulator ilmiah Python dengan tokenizer dan parser recursive-descent sendiri. Dipakai tool **Calculator** di repo `cassandra-home`, yang menjalankan file Python ini di browser lewat Pyodide. Tata bahasa, daftar fungsi, dan kode galat ada di `README.md`.

- `calculator/parser.py`: tokenizer, parser, `CalcError`, batas input (`MAX_LENGTH = 200`)
- `calculator/evaluate.py`: evaluasi AST sendiri menjadi `value` dan `display`
- `tests/`: pytest

## Perintah

Python 3.10 atau lebih baru.

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
```

## Aturan kode

- Hanya standard library. Jangan pernah memakai `eval`, `exec`, atau modul `ast`.
- Perubahan aturan hitung disertai tes di `tests/` dan pembaruan tabel di `README.md`.
- Komentar, docstring, dan README berbahasa Inggris.

## Deploy dan dampak ke repo lain

Push ke `main` menjalankan pytest lalu menerbitkan file Python ke GitHub Pages di `/py/calculator/` (`.github/workflows/pages.yml`).

- Workflow menyalin `__init__.py`, `parser.py`, dan `evaluate.py` **satu per satu**. Modul baru harus ditambahkan ke baris `cp` itu.
- `cassandra-home` memuat file dari URL tersebut. Perubahan nama atau signature `evaluate`, kode `CalcError`, atau `MAX_LENGTH` harus diselaraskan di `cassandra-home/src/tools/calculator.ts` dan `calculator.worker.ts`.

## Git: commit & push (wajib)

Berlaku untuk semua agent dan semua perubahan, sekecil apa pun.

1. **Sebelum commit & push, tanya dulu** ke pengguna: mau commit & push sendiri, atau agent yang melakukannya? Tunggu jawabannya.
2. Bila pengguna memilih sendiri: jangan jalankan `git commit` atau `git push`. Cukup sebutkan file yang berubah.
3. Bila agent yang melakukannya: **tanya lagi mau diisi apa pesan commit-nya**, lalu pakai pesan itu persis. Jangan mengarang pesan, dan jangan commit sebelum dijawab.
4. Persetujuan hanya berlaku untuk commit & push saat itu. Untuk perubahan berikutnya, tanya lagi.

### Identitas (bila agent yang commit & push)

Author **dan** committer harus `cassieorcasey <sheishirorakki@gmail.com>`. Atur di repo ini (tanpa `--global`):

```bash
git config user.name "cassieorcasey"
git config user.email "sheishirorakki@gmail.com"
git commit -m "<pesan dari pengguna>"
git log -1 --format='%an <%ae> | %cn <%ce>'
```

Variabel lingkungan `GIT_AUTHOR_*` dan `GIT_COMMITTER_*` mengalahkan `git config`. Bila `git log` menampilkan identitas lain, hapus variabel itu, jalankan `git commit --amend --reset-author --no-edit` pada commit yang belum di-push, lalu periksa lagi sebelum push.

### Verifikasi lewat API GitHub (wajib, setelah push)

Jalankan untuk setiap commit yang baru di-push (ganti `HEAD` dengan SHA lain bila lebih dari satu):

```bash
gh api "repos/cassieorcasey/calculator/commits/$(git rev-parse HEAD)" --jq '[.author.login, .committer.login, .commit.author.email, .commit.committer.email]'
```

Hasil yang benar:

```json
["cassieorcasey","cassieorcasey","sheishirorakki@gmail.com","sheishirorakki@gmail.com"]
```

`author.login` harus `cassieorcasey` (id akun 217584528). Tanpa `gh`, pakai `GET https://api.github.com/repos/cassieorcasey/calculator/commits/<sha>` (repo privat perlu autentikasi) atau tool `get_commit` bila tersedia.

Laporkan hasilnya ke pengguna. Bila tidak cocok, atau API tidak bisa diakses, katakan apa adanya dan jangan menyebutnya terverifikasi. Jangan rewrite history atau force push tanpa izin.
