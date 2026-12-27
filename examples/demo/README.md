# Reading Queue

## English

From the kit source root, run `python examples/replay.py` with Python 3.10 or newer.
The script works in temporary folders, checks actual exit codes and output, and
removes both copies on exit. The first **FAIL** is intentional. The replay itself
should exit successfully.

1. The synthetic brief asks for unique article slugs in input order. The starter
   command prints `sun rain sun` instead of `sun rain`. The replay checks that
   the failing test matches the evidence in [STATE.json](STATE.json), checkpoints
   revision 1 and exports it.
2. A fresh folder receives only the ZIP. A new CLI process must recover the
   status, both tasks, failure evidence, open question and next action.
3. With the original code available separately, the replay applies a fixed local
   edit, reruns the check and saves revision 2. Its summary labels the earlier failure as stale.
   The first ZIP must still yield the
   same handoff. Whether `Sun` and `sun` should match stays open.

The script simulates a session boundary, without calling a model. It runs only
the commands built into this example. The ZIP holds project notes. Access to
the source code is separate.
For a manual run, copy the two Python files to a new folder, initialize the kit
there, run `python check_queue.py` and check the output before using the sample
draft. Its revision fields apply only to a fresh project.

## Türkçe

Kitin kaynak dizininde Python 3.10 veya üzeriyle `python examples/replay.py`
çalıştırın. Betik geçici klasörler oluşturur, komutların çıkış kodlarını ve
çıktılarını kontrol eder, sonunda klasörleri kaldırır. İlk **FAIL** beklenen
sonuçtur. Betiğin kendisi başarıyla tamamlanmalıdır.

1. Örnek komut, makale kısa adlarını ilk göründükleri sırayla birer kez
   yazmalıdır. Başlangıçta `sun rain` yerine `sun rain sun` yazar. Betik hatanın
   [STATE.json](STATE.json) içindeki kanıtla eşleştiğini kontrol eder ve ilk
   revizyonu kaydedip ZIP olarak dışa aktarır.
2. Boş bir klasöre yalnızca ZIP kopyalanır. Yeni CLI işleminin durumu, iki
   görevi, test kanıtını, açık soruyu ve sonraki adımı geri getirmesi gerekir.
3. Betik asıl çalışma klasöründeki kodu düzeltir, testi tekrar çalıştırır ve
   ikinci revizyonu kaydeder. Yeni özet ilk hatanın eski sürüme ait olduğunu
   belirtir. İlk ZIP hâlâ aynı özeti vermelidir. `Sun` ve
   `sun` ifadelerinin eşdeğer sayılıp sayılmayacağı açık kalır.

Bu bir oturum geçişi simülasyonudur. Model çağrısı yapılmaz. Betik yalnızca
örnekte önceden tanımlanmış komutları çalıştırır. ZIP proje notlarını içerir.
Kaynak koda ayrıca erişmeniz gerekir. Elle denemek için iki Python dosyasını
yeni bir klasöre kopyalayın, kiti orada başlatın ve `python check_queue.py`
çıktısını kontrol edin. Örnek taslaktaki revizyon alanları yalnızca yeni bir
proje için uygundur.
