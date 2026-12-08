# MELODI Blog (`melodi_blog`)

Module CMS éditorial autonome en mode **Headless** pour MELODI ERP.

- **Back-office Admin SPA** : `/admin/melodi_blog/` (MelodiJS + TypeScript + SCSS + éditeur riche **Quill.js**).
- **API REST Admin** : `/api/melodi_blog/posts`, `/categories`, `/tags`, `/comments` (RBAC strict).
- **API REST Publique Headless** :
  - `GET /api/melodi_blog/public/posts`
  - `GET /api/melodi_blog/public/posts/<slug>`
  - `GET /api/melodi_blog/public/categories`
  - `GET /api/melodi_blog/public/tags`
  - `POST /api/melodi_blog/public/comments`
- **Intégrations optionnelles** (`integration_with_module`) : `base`, `melodi_media`, `melodi_search`, `melodi_notifications`.
