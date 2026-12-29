# Context Handoff Kit · Portable prompts

## Türkçe

Kurulum gerektirmeyen bu paketi yerelde açın. İçindeki dosyaların tümünü yeni sohbete yüklemeniz gerekmez.

`CODEX.tr.md` yerel Codex kurulumunun içerdiği talimatları gösterir. Otomatik akış için CLI ve proje kancaları gerekir.

`AUTO.tr.md` yalnızca CLI ile etkinleştirilmiş projelerdeki ajanlar içindir. Şablon tek başına dosya kaydetmez.

1. **İlk sohbet** için `START.tr.txt` metnini inceleyin ve yapıştırın. Yanına boş `STATE.json` şablonunu ekleyin. Daha basit bir seçenek için `HANDOFF.md` dosyasını ekleyip ajandan aynı alanları bu belge üzerinde güncellemesini isteyin. Tek bir güncel kopya tutun. `EXAMPLE.json` yalnızca kurmaca bir örnektir.
2. **Çalışırken** önemli kararlardan, değişikliklerden ve testlerden sonra yeni bir kopya kaydedin. Her kaydın kaynağını yazın. Kod değiştiğinde sürüm etiketini güncelleyin. CLI olmadan JSON kullanıyorsanız üç üst bilgi alanını ilk değerlerinde bırakın ve kronolojiyi dosya adında tutun. Örneğin `brief-01.json`, ardından `brief-02.json`.
3. **Devretmeden önce** dosyayı elle gözden geçirin. İsimleri, kişisel verileri, anahtarları, özel yolları ve ham günlükleri çıkarın. Elle kullanımda otomatik tarama, sürüm doğrulama veya bağlam uyarısı çalışmaz.
4. **Yeni sohbet** için yalnızca son gözden geçirilmiş dosyayı yükleyin ve `RESUME.tr.txt` metnini bir kez yapıştırın. Kod gerekiyorsa ayrıca erişim verin. Eski testlerin hâlâ geçerli olduğunu varsaymayın.

## English

Unzip locally. Keep one current brief. The example contains invented project data.

`CODEX.md` shows the instructions used by the local Codex integration. It requires the installed CLI and trusted project hooks.

`AUTO.md` is for agents in CLI-enabled projects only. A template alone cannot save files.

1. Review and paste `AGENTS.md` into your first chat with a blank `STATE.json`. For a lighter workflow, provide `HANDOFF.md` instead and ask the assistant to maintain those sections.
2. Save an updated copy after each meaningful decision, edit, test or blocker. Record sources. Update the code reference when code changes. In manual JSON mode keep the initial schema and revision fields unchanged and number your copies, for example `brief-01.json` and `brief-02.json`.
3. Review the current file. Remove private data, credentials, machine paths and raw logs. The manual workflow has no automated privacy scans, revision checks or context warnings.
4. Attach only the reviewed current brief to a new chat. Paste `RESUME.txt` once. Provide authorized access to the relevant code separately and recheck any critical evidence.
