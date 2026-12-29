# Local Codex handoffs

[English setup](../README.md#set-up-local-codex-once) · [Türkçe](#türkçe)

## What you authorize

`context-handoff codex install` authorizes future main-agent sessions in **one trusted local development project** to read and update a public-safe brief. Start local Codex from that root with the same trusted Python environment on PATH. Use one active development agent at a time. Any local process with the same filesystem permissions can impersonate the client. The kit does not authenticate people, chats or subagents. Avoid shared or untrusted working directories.

Use a dedicated virtual environment on macOS, Linux or Windows. In the kit source run `python -m venv .venv`, then activate with `source .venv/bin/activate` on bash/zsh or `.\.venv\Scripts\Activate.ps1` in PowerShell if permitted. Run `python -m pip install --upgrade .`. Keep this environment available when launching Codex. Isolated Python mode ignores user-site packages and PYTHONPATH. Check for unexpected commands shadowing Python before trusting project hooks.

Run setup **in the target project**, once. Supply a public label with `--name` on first use. An existing clean brief or untouched starter draft is reused. If a previous workflow has pending edits, reconcile them first. Disable previous automation with `context-handoff auto disable` if appropriate. That command removes only its own unchanged instructions. Review any manually configured legacy hooks separately.

The installer appends one marked block to `.codex/config.toml`. It never edits `AGENTS.md`, `hooks.json`, global files, approval policy or trust settings. It checks pre-existing TOML for conflicts with Python 3.11+ and fails safely on older Python when parsing is required. The original bytes remain in place before the new block. When both hook formats exist Codex can warn and run both. Review the combined set. The local marker and queue stay under the ignored `.handoff` directory. The project config may be tracked by Git. Review it before committing. Move or copy the project only after uninstalling the integration, then opt in again at the new root.

## Automatic path

| When | What happens |
| --- | --- |
| A local session starts or resumes | SessionStart provides fixed instructions in English or Turkish. The hook never injects note contents into developer instructions. |
| The agent begins work | The local MCP tool `handoff_read` returns the current brief as untrusted data. The server remembers its exact draft digest for the next update. |
| An apply_patch event occurs | PostToolUse reminds the agent to verify meaningful work and marks an edit as unconfirmed. It does not claim a successful change. |
| A decision, change, check or blocker needs recording | The agent calls `handoff_update` with new facts only. The server validates the merged state and stages one private candidate. |
| The update tool finishes | PostToolUse verifies the candidate, base revision, digest and current draft under the writer lock, then commits once. A duplicate or unchanged update adds no revision. |
| A hook is missed or interrupted | PreCompact, Stop, Interrupt, SessionEnd and the next SessionStart can finalize a valid pending candidate. The short host timeouts for interruption and shutdown may defer recovery to the next start. |

The [agent instructions](../handoff_kit/templates/CODEX.md) and [merge rules](FORMAT.md#record-a-milestone) describe the data. The first update fills project details, status, a requirement and at least one next step. Each reported code change needs a summary, paths, source, before, after and reason. Missing code references become unknown on new changes. Never record unobserved tests as passing. The tool reads the current brief only. For historical questions use the month index and bounded search.

## Checks and recovery

- Run `context-handoff codex status`. An installed block does not prove host trust. `session_start_seen` records whether a start hook ran since installation. `edit_unconfirmed` flags an observed edit without a subsequent confirmed checkpoint. This cannot detect every change or every omission. Check `latest` and `queued`. Verify the current brief with `context-handoff validate` and `context-handoff resume`.
- For a missing server, check `codex mcp get handoff_kit`, Python on PATH, the working directory, project trust and `/hooks`. If access is blocked, review the cause. The kit never grants itself permissions, retries model turns or overrides a refusal.
- If `queued` stays true, keep `.handoff/CODEX_PENDING.json` private. Start a new trusted session at the same root. No new notes are saved when the draft, pending bytes or base conflict. The normal workflow blocks local resume, export and manual checkpoints until the pending update is resolved. Read-only history and previously exported bundles remain available.
- For an actual conflict, stop writers, keep a private backup of the whole directory and inspect the current draft, pending state and latest revision. Follow [recovery guidance](FORMAT.md#common-operations-and-recovery) for a stale lock. To resolve by hand, uninstall the integration, move the pending file to a separate private backup, merge only reviewed facts into the current draft and validate before checkpointing. Never replace a newer draft with the queued copy. Keep old revisions intact.
- `context-handoff codex uninstall` revokes the marker before removing the exact generated block. A modified block is left for review. Other settings, old notes and outstanding candidates are preserved. Restart Codex. The separate legacy `auto` mode has its own switch.

## Scope and host support

The kit uses a local [stdio MCP server](https://developers.openai.com/codex/mcp/) with two tools and synchronous [project hooks](https://developers.openai.com/codex/hooks/). The server accepts only those tools and basic protocol messages. It runs no shell, opens no network connection and requests no credentials. Hook commands ignore stdin, including user prompts, messages, transcript paths and tool outputs. The host can still send model-visible tool data to its configured provider. Keep customer details, private links and messages out of notes. Check the [security guide](../SECURITY.md).

[Local project settings](https://developers.openai.com/codex/config-advanced/) require a trusted project. Managed policy, missing tools, older releases or cloud orchestration can prevent these hooks from running. Local command hooks do not run on the cloud coordinator. [AGENTS.md discovery](https://developers.openai.com/codex/guides/agents-md/) remains independent of this integration. The [CLI](https://developers.openai.com/codex/cli/reference/) and [SDK](https://developers.openai.com/codex/sdk/) can drive agents, but the kit starts no extra agent. A host may require confirmation. Nothing can reconstruct a decision that the agent never submitted. The integration never reads a transcript to fill that gap.

## Türkçe

[Kurulum](../README.tr.md#yerel-codex-için-bir-kez-kurun) bir proje için sonraki yerel Codex geliştirme oturumlarını da kapsar. Yalnız güvenilir bir proje ve aynı anda tek ana ajan kullanın. Bu bilgisayarda aynı dosya izinlerini taşıyan başka işlemler de araçlara erişebilir. Kit sohbet, kullanıcı veya alt ajan kimliği doğrulamaz.

- Kitin kaynak dizininde `python -m venv .venv` çalıştırın. Bash ve zsh için `source .venv/bin/activate`, izin verilen PowerShell ortamında `.\.venv\Scripts\Activate.ps1` ile ortamı açın. `python -m pip install --upgrade .` ile kurun. Codex’i aynı Python ortamından proje kökünde çalıştırın. İzole Python kullanıcıya özel paket dizinini ve PYTHONPATH değerini kullanmaz.
- Mevcut kayıtlarınızı doğrulayın. Önceki akıştan bekleyen taslak varsa inceleyin. Uygunsa eski otomasyonu `context-handoff auto disable` ile kapatın. Kurulum `.codex/config.toml` dosyasına sınırları işaretli tek bölüm ekler. Var olan TOML için Python 3.11+ kullanın. Bir de `hooks.json` varsa Codex iki kaynaktaki kancaları birlikte çalıştırabilir. Kopya kancaları gözden geçirin. Genel ayarlar ve güven izinleri değiştirilmez.
- Oturum açıldığında sabit talimatlar yüklenir. `handoff_read` güncel özeti okur. `handoff_update` yeni bilgiyi doğrular ve kuyruğa koyar. `PostToolUse` kaydı tamamlar. Eksik kalırsa bağlam daralması, durma, kesinti, oturum sonu veya yeni oturum açılışında yeniden denenebilir. Ajanın göndermediği bilgiler kurtarılamaz. Bulut tarafından yönetilen oturumlarda bu yerel komut kancaları desteklenmez.
- `context-handoff codex status` çıktısındaki `session_start_seen` yalnız kurulumdan beri başlangıç kancasının görüldüğünü gösterir. `queued` sürekli doğruysa çalışma klasörünü, `codex mcp get handoff_kit` çıktısını ve `/hooks` izinlerini kontrol edin. Aynı kökte yeni bir güvenilir oturum açın. Çakışmada taslağı, eski kayıtları ve bekleyen dosyayı koruyun. Kuyruk çözülene kadar yerel devam, dışa aktarma ve elle kayıt engellenir.
- Elle kurtarmak gerekirse diğer yazıcıları durdurun, klasörü özel bir yere yedekleyin ve `context-handoff codex uninstall` çalıştırın. Bekleyen `.handoff/CODEX_PENDING.json` dosyasını ayrı bir özel yedeğe taşıyın. Sadece doğrulanan bilgileri güncel taslakla birleştirin. Eski kayıtlara dokunmayın. `validate` ve `checkpoint` ile doğrulayın. Kurulumu ancak sonra yenileyin.
- Kaldırma, üretilen bölüm değişmişse güvenli biçimde durur ve yetkiyi iptal eder. Kullanıcı düzenlemelerini, notları ve bekleyen veriyi korur. Projeyi taşımadan önce kaldırın. Yeni klasörde yeniden yetki verin. Proje ayarını Git’e eklemeden önce inceleyin.

Kancalar olay girdisini okumaz. Yerel sunucu ağ bağlantısı kurmaz. Codex araç sonuçlarını yapılandırılmış model sağlayıcısına gönderebilir. Kişisel veri, müşteri bilgisi, imzalı bağlantı, parola veya konuşma dökümü eklemeyin. Kapsamlı gizlilik garantisi yoktur.
