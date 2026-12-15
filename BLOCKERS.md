# Blockers and fallbacks

- Phase 0: The configured upstream filename, `bestl.pt`, is absent. The tree's `best.pt` lacks a verified checkpoint-specific license and training provenance. The verified Ultralytics COCO YOLOv8n checkpoint supports startup checks. Its taxonomy has no drone class, so successful startup is no evidence of drone detection.
- Phase 0: The upstream and fork expose only `dev`. A PR against `main` will require that branch to exist. The work branch is `enhancements`.

- Phase 9 used the fork's only base branch, `dev`, for the pull request because GitHub still exposes no `main` ref. The delivery branch is `enhancements`.
