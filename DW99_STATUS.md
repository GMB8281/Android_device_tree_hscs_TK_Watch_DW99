# DW99 — Status do port LineageOS 24.0 / Android 17

Documento de continuidade. Separa o que está **comprovado por saída de terminal**
do que é **hipótese** ou **pendente**. Última atualização: 25/12/2026.

Regra de leitura: nada aqui deve ser tratado como "pronto para flash". Nenhuma
imagem experimental foi gravada no relógio até esta data.

---

## 1. Identificação

| Item | Valor |
|---|---|
| Dispositivo | Smartwatch DW99 |
| SoC | Unisoc/Spreadtrum SL8541E / SC9832E (Sharkle) |
| Alvo | LineageOS 24.0 / Android 17 (`PLATFORM_VERSION=17`) |
| Produto | `lineage_sl8541e_1h10` |
| Lunch | `lineage_sl8541e_1h10-cp2a-userdebug` |
| Kernel alvo | Linux 7.3.8 (`dw99_mainline_test`, branch `upgrade-linux-7.3`) |
| Kernel stock | Linux 4.4.83 |
| Esquema de partição | **A-only**, `boot` e `recovery` independentes |
| Bootloader | Desbloqueado por exploit (informado pelo usuário) |

Bootloader desbloqueado **não** implica que ele aceite qualquer chave/raiz AVB.
Isso ainda não foi testado.

---

## 2. Repositórios e commits de referência

| Componente | Repositório | Branch | Commit de referência |
|---|---|---|---|
| Device tree | `GMB8281/Android_device_tree_hscs_TK_Watch_DW99` | `main` | `d42f745` |
| Kernel | `GMB8281/dw99_mainline_test` | `upgrade-linux-7.3` | `d218e87de09e` |
| Vendor blobs | `GMB8281/proprietary_vendor_s10_sl8541e_1h10-dw99` | `main` | `2e124df` |
| Manifestos | `GMB8281/local_manifests_dw99` | `lineage-24.0` | `73021ae` |

Manifesto local: `.repo/local_manifests/DW99_A17.xml`.

Commits do device tree nesta etapa:
- `dbb3419` — BoardConfig: defconfig DW99, A-only, partição vendor real, Clang do kernel.
- `4fbef7b` — correção do nome do módulo fstab + `PRODUCT_HOST_PACKAGES += dtbToolSprd`.
- `d42f745` — `tools/` (empacotador legado, dtbtool-sprd, headers) + `.gitignore`.

Kernel: `d218e87de09e` — correção da indentação da entrada `dw99.dtb` no Makefile de DTS.

---

## 3. Comprovado (não reinvestigar sem motivo)

- [x] `lunch` funciona; produto reconhecido.
- [x] Defconfig `lineageos_dw99_72_defconfig`.
- [x] Kernel Linux 7.3.8 compilado **manualmente via Kbuild** (fora do Soong).
- [x] `dw99.dtb` compilado; `dw99-hyperos-native.dtb` não selecionado
      (depende de `CONFIG_VP19_NATIVE_USERDATA`, desabilitada).
- [x] `dt.img` Spreadtrum (magic `SPRD`, versão 1) gerado com `dtbTool-sprd`.
- [x] `dtbtool.c` recompilado da cópia in-tree reproduziu o `dt.img` **bit a bit**.
- [x] `dt.img` de referência stock também reconstruído bit a bit
      (`2a77c0f054e1c5e16bd8fbfc536957f1982c54802c4aa085bba886dcdf29b66b`).
- [x] Headers stock de boot/recovery isolados (2048 bytes cada).
- [x] Empacotador Python validado em `--header` e `--template`: boot e recovery
      stock reconstruídos **bit a bit iguais**.
- [x] Payloads experimentais (kernel 7.3.8 + ramdisk **stock** + DT novo) cabem
      nas partições com a reserva AVB de 69.632 bytes. **São pré-AVB.**
- [x] A-only confirmado: `AB_OTA_UPDATER=false`, `TARGET_OTA_ALLOW_NON_AB=true`.
- [x] Fingerprint público da chave AOSP `testkey_rsa4096.pem` **idêntico** à raiz
      do VBMeta stock: `2597c218aae470a130f61162feaae70afd97f011`.
- [x] PAC validado pelo `upac` (CRC1 `0x6799`, "Integrity check passed").
- [x] DHTB do `vbmeta.img` stock dissecado e digest conferido.
- [x] Partição vendor corrigida: Make **e** Soong concordam
      (`TARGET_COPY_OUT_VENDOR=vendor`, `VendorPath=vendor`, `BuildingVendorImage=true`).

## 4. Pendente

- [ ] Compilar o host tool `dtbToolSprd` dentro do build (bloqueado, ver §5).
- [ ] Implementar os dois Makefiles de integração (§10).
- [ ] Kbuild **integrado** ao build Android (hoje só manual).
- [ ] Geração automática do `dt.img` SPRD.
- [ ] Ramdisks reais do Android 17 no empacotador legado + remedir tamanhos.
- [ ] Footers AVB no fluxo customizado, VBMeta e reempacotamento DHTB.
- [ ] Validar rollback index/location do recovery com `avbtool info_image`.
- [ ] Confirmar o filesystem real do vendor stock (ver §12).
- [ ] ROM completa.
- [ ] Plano de flash reversível.

---

## 5. Bloqueio atual — Soong / fsgen

Sintoma (tentativa mais recente, `m dtbToolSprd -j1`):

```
error: build/soong/fsgen/Android.bp:41:1:
dependency "" of "lineage_sl8541e_1h10_generated_system_image" missing variant:
    os:android,arch:arm64_armv8-a
available variants:
    os:android,image:vendor,arch:arm64_armv8-a,link:shared
    os:android,image:vendor,arch:arm_armv7-a-neon,link:shared
    os:android,image:recovery,arch:arm64_armv8-a,link:shared
```

O erro equivalente ocorre para `arm_armv7-a-neon`. Antes da correção da partição
vendor, o nome impresso era `android.hardware.health@2.1-impl`.

Fatos estabelecidos:
- `android.hardware.health@2.1-impl` é `vendor: true` + `recovery_available: true`,
  sem variante core/system **por design**. Não adicionar `system: true`.
- A causa de configuração `VendorPath = system/vendor` **já foi corrigida** e
  confirmada nas variáveis do Soong. Não repetir esse diagnóstico.
- A lista de "available variants" é idêntica nos dois erros, o que sugere que o
  alvo da aresta continua sendo o mesmo módulo, com o nome impresso vazio.
  **Não** está provado que `PRODUCT_HOST_PACKAGES` causou a mudança.

Hipótese **eliminada**: a continuação pendurada `zram.sh \` no `device.mk` tem uma
linha em branco depois, então o Make encerra o statement ali e não engole o
`PRODUCT_PACKAGES` seguinte. Não é a origem do nome vazio.

Suspeito **registrado, não investigado**: `BOARD_VNDK_VERSION=28` ainda presente no
`BoardConfig.mk` (legado de Android 9). Pode interferir na criação de variantes do
`cc` no Android 17. Não alterar sem evidência.

Próxima investigação: `collectDepsMutator`, `crossPartitionRequiredMutator`,
`removeOverriddenDeps`, `setDepsMutator`, `generateDepStruct` em
`build/soong/fsgen/fsgen_mutators.go`, correlacionando com o log final.
Não editar AOSP global sem prova de bug upstream.

---

## 6. Máquina de build — restrição real de memória

A máquina atual (28 GiB de RAM + 37 GiB de swap, zram0 de 8 GiB com `lzo-rle`)
**não é suficiente** para a análise do Soong no Android 17:

- `soong_build` chegou a ~21,6 GiB de RSS com 32 GiB de swap ocupado e ~184 MiB
  de RAM disponível.
- PSI `full avg10` entre 18% e 25%; o Siso reportava `memory stall >500 ms/s`.
- Tentativa anterior com `-j16` morreu em **137/OOM** (`memory.peak`
  26.267.586.560 bytes, `oom_kill=1`).
- A execução mais recente foi **cancelada pelo usuário**; não há veredito do fsgen.

Nota: `-jN` limita o Ninja/Siso, **não** o `soong_build`. O `soong_build` roda com
`env -i` (ambiente limpo), então `GOMEMLIMIT`/`GOGC` exportados no shell **não**
chegam ao runtime Go. O caminho eficaz é zram com `zstd` + swap em disco, ou mais RAM.

A análise do Soong é persistida em disco: esse custo é pago uma vez, e só repete
quando muda um input (Android.bp/mk, glob, product config). Agrupe edições.

---

## 7. Layout legado de boot (medido no firmware stock)

| Campo | boot.img | recovery.img |
|---|---|---|
| Tamanho da partição | 36.700.160 (35 MiB) | 36.700.160 |
| Page size | 2048 | 2048 |
| Kernel stock | 17.922.976 | mesmo |
| Ramdisk comprimido | 1.374.667 | 5.016.664 |
| DT Spreadtrum | 276.480 | 276.480 |
| Segundo estágio | 0 | 0 |
| Kernel addr | 0x00008000 | 0x00008000 |
| Ramdisk addr | 0x05400000 | 0x05400000 |
| Cmdline | `console=ttyS1,115200n8 buildvariant=user` | igual |

- Magic `ANDROID!`; `dt_size` no offset **0x28**; seção SPRD **depois** do ramdisk
  e do eventual segundo estágio.
- **Não** usar `mkbootimg --dtb` nem `mkdtimg` como substituto desse layout.
- `dtbTool-sprd -p` recebe o **diretório** que contém o `dtc`
  (`prebuilts/misc/linux-x86/dtc`), não o caminho do executável. `-s 2048`.
- DTB do DW99: `sprd,sc-id = <0x2668 0x1 0x20000>` → chipset 9832, platform 1,
  rev 131072.

## 8. Partições (XML do PAC)

| Partição | Tamanho |
|---|---|
| boot | 35 MiB = 36.700.160 |
| recovery | 35 MiB = 36.700.160 |
| system | 3800 MiB |
| cache | 150 MiB |
| vendor | 400 MiB = 419.430.400 |
| vbmeta / vbmeta_bak | 1 MiB cada |

`fastboot getvar partition-size` retornou vazio neste aparelho; os valores vêm do
XML do firmware, não de leitura direta.

---

## 9. AVB / VBMeta / DHTB

- `BOARD_AVB_ENABLE := true`, `BOARD_AVB_MAKE_VBMETA_IMAGE_ARGS += --flags 3`.
  `3 = HASHTREE_DISABLED(1) + VERIFICATION_DISABLED(2)`. Isso **não** garante
  aceitação pelo bootloader.
- Raiz: `external/avb/test/data/testkey_rsa4096.pem`, cujo fingerprint público
  coincide com a raiz stock. **Não gerar novas chaves** sem necessidade demonstrada.
- Sem `BOARD_AVB_BOOT_KEY_PATH` → descritor de hash do boot entra no VBMeta principal.
- Recovery A-only: assinado independentemente com `BOARD_AVB_RECOVERY_KEY_PATH`;
  **não** recebe chain descriptor no VBMeta principal.
- `BOARD_AVB_RECOVERY_ROLLBACK_INDEX=1` / `...LOCATION=1` configurados, mas o stock
  encadeava recovery na location **2**. Verificar o footer real com
  `avbtool info_image` antes de assumir qualquer coisa.
- Cadeias stock (referência): boot loc 1 `ea410c1b…`, recovery loc 2 `d9093b9a…`,
  system loc 3 `e2c66ff8…`, vendor loc 4 `9885bf5b…`, modem/dsp loc 5–8 `e93e7d91…`.
- `vbmeta.img` stock: 12.800 bytes = **header DHTB de 512 bytes** + payload AVB de
  12.288 bytes (`AVB0`). Magic `DHTB`, versão 1, tamanho do payload no offset 0x30,
  SHA-256 do payload no header. Reempacotar com tamanho e digest **reais** do novo
  payload — não assumir 12.288 bytes.
- `vbmeta_bak` permanece intocado nos primeiros testes.
- `CheckFlag=2` no XML **não** significa desativar AVB nem pular gravação.
  `upac ops` **não** simula o ResearchDownload.

---

## 10. Integração planejada (ainda não implementada)

```
device/s10/sl8541e_1h10/
├── BoardConfig.mk
├── build/tasks/dw99_bootimg.mk        # PENDENTE — regras tardias
└── tools/
    ├── dw99_legacy_mkbootimg.py       # pronto, validado
    ├── dw99_legacy_mkbootimg.mk       # PENDENTE — hook antecipado
    ├── dtbtool-sprd/{Android.bp,dtbtool.c,LICENSE.md,README.md}
    └── boot-header/{boot-header.bin,recovery-header.bin}
```

Fatos do build system já inspecionados:
- `BOARD_CUSTOM_BOOTIMG_MK` é incluído cedo em `build/make/core/Makefile` (~linha 2885).
- `include_makefiles` carrega `device/*/*/build/tasks/*.mk` tarde (~linha 8120),
  depois das tasks de vendor, incluindo `kernel.mk`.
- Ativar `BOARD_CUSTOM_BOOTIMG_MK` **suprime** as regras padrão de boot/recovery
  **e** desativa a geração padrão de `dt.img` em `vendor/lineage/build/tasks/dt_image.mk`.
  O device tree passa a ser responsável por tudo, inclusive footers AVB.
- `BOARD_CUSTOM_DTBIMG_MK` **não** é o mecanismo adequado para o `dt.img` SPRD legado.
- Ramdisks: usar `INSTALLED_RAMDISK_TARGET`, `recovery_ramdisk`, `recovery_kernel`.
- Ferramenta host: usar `$(HOST_OUT_EXECUTABLES)/dtbToolSprd`. **Nunca** `~/Tools/...`.

---

## 11. Artefatos e hashes

Dentro da árvore (regeneráveis):

| Artefato | Tamanho | SHA-256 |
|---|---|---|
| `out/dw99-kernel-manual/arch/arm64/boot/Image` | 30.267.400 | `afb53fb344eb92235dfb54d3a90c957e89fccaf390e57469f63e5735d77ba2a9` |
| `.../dts/sprd/dw99.dtb` | 278.868 | `209022a7c62893c13f94625105409eb55ac1692fb42db80012423e90dfbc399e` |
| `dt.img` novo | 282.624 | `cad43bd2cbf1888496ed17e93fd13840167c24962c7cfef975dc55819c2c6899` |

Reconstruções bit a bit do stock (validação do empacotador):

| Imagem | Tamanho | SHA-256 |
|---|---|---|
| boot | 19.578.880 | `bda569e8f01264f25ec45e6efb28a4ab67e9b6894c9735906e7db575cfcd666a` |
| recovery | 23.220.224 | `b2f9438a37125ed7e7d17b7ea0ef73bbad57cedf3a29f195355878ab31746252` |

Payloads pré-AVB (**não flasháveis**), com ramdisk stock e reserva AVB de 69.632:

| Payload | Tamanho | Margem |
|---|---|---|
| boot | 31.930.368 | 4.700.160 |
| recovery | 35.571.712 | 1.058.816 |

> A margem do recovery é de apenas ~1,06 MiB **com o ramdisk stock**. Remedir com
> o ramdisk real do Android 17 antes de assumir que continua cabendo.

> **Atenção ao hash do `Image`:** ele foi gerado no commit `a179e85a5c10-dirty`.
> O `setlocalversion` embute o revisão git na versão do kernel, então um rebuild
> após `d218e87de09e` produzirá um `Image` **diferente**. Hash diferente ≠ erro.

**Fora do Git** (transferir à mão entre máquinas, não publicar):
- `~/DW99_firmware_analysis/` — PAC stock, `boot.img`, `recovery.img`, `vbmeta.img`,
  `legacy-header-test/`, `artefatos-linux73/` (cópias + `SHA256SUMS`).
- `~/Tools/` — `upac` (análise de PAC), `dtbtool-sprd` (fonte de referência),
  `dtbTool-sprd` (binário de referência). **Nenhum deles é usado pelo build.**

---

## 12. Armadilhas conhecidas

1. `TARGET_FORCE_PREBUILT_KERNEL`: **qualquer** valor não vazio força o prebuilt em
   `vendor/lineage/build/tasks/kernel.mk` — inclusive `false`. Para compilar do
   fonte, **remover a variável e o bloco inteiro**, não atribuir `false`.
   Só fazer isso quando os hooks customizados estiverem prontos.
2. `BOARD_VNDK_VERSION=28` ainda presente — legado, suspeito não investigado (§5).
3. Bindgen escolhe `libclang` de `clang-r584948b` mesmo com
   `TARGET_KERNEL_CLANG_VERSION := r596125`. É aviso; não bloqueia o `lunch` nem
   prova que o Kbuild use o Clang errado.
4. `.gitignore` / `.git/info/exclude` afetam **apenas o Git**. Make/Soong/Kbuild não
   os leem. Artefatos ignorados continuam no disco e não mudam o build.
5. `scripts/basic/built-in.a` é artefato Kbuild rastreado; fica sujo localmente e
   não é publicado. Num clone novo o Kbuild o regenera.
6. `YAFFS_IMG2` no esquema do PAC é o tipo do arquivo de download, **não** prova do
   filesystem interno. O `ext4` do vendor veio de árvore pública de referência da
   mesma plataforma e ainda precisa ser validado contra o firmware stock.

---

## 13. Proibições

- Não gravar imagens pré-AVB/experimentais no relógio.
- Não sobrescrever `prebuilts/kernel`, `prebuilts/dt.img`, nem os stock
  `boot.img`/`recovery.img`/`vbmeta.img`. Não tocar em `vbmeta_bak`.
- Não remover/comentar os três pacotes Health, nem criar variante system para o HAL.
- Não editar `hardware/interfaces` ou `build/soong` sem causa comprovada.
- Não gerar novas chaves AVB por enquanto.
- Não usar `TARGET_FORCE_PREBUILT_KERNEL := false`.
- Não afirmar que o kernel está integrado ao build Android (só manual até aqui).
- Não afirmar que `dtbToolSprd` compilou sem ver o ELF em `out/host/linux-x86/bin/`.
- Não tratar `upac ops` / `CheckFlag=2` como prova de comportamento de flash.

---

## 14. Comandos de reprodução

```bash
# Configurar
cd ~/android/lineage-24.0
source build/envsetup.sh
lunch lineage_sl8541e_1h10-cp2a-userdebug

# Kernel manual
K="$PWD/kernel/s10/sl8541e_1h10"
KOUT="$PWD/out/dw99-kernel-manual"
CLANG="$PWD/prebuilts/clang/host/linux-x86/clang-r596125/bin"
make -C "$K" O="$KOUT" ARCH=arm64 LLVM="$CLANG/" lineageos_dw99_72_defconfig
make -C "$K" O="$KOUT" ARCH=arm64 LLVM="$CLANG/" -j8 Image dtbs

# dt.img SPRD (usar o host tool in-tree quando ele compilar)
DTB="$KOUT/arch/arm64/boot/dts/sprd/dw99.dtb"
mkdir -p /tmp/dw99-linux-7.3-dtb/input
cp "$DTB" /tmp/dw99-linux-7.3-dtb/input/dw99.dtb
out/host/linux-x86/bin/dtbToolSprd -v \
    -p "$PWD/prebuilts/misc/linux-x86/dtc" -s 2048 \
    -o /tmp/dw99-linux-7.3-dtb/dt.img /tmp/dw99-linux-7.3-dtb/input

# Alvo host bloqueado (log sempre em arquivo)
set -o pipefail
m dtbToolSprd -j1 2>&1 | tee /tmp/dw99-dtbtool-build.log
```

---

## 15. Máquina nova / VPS

```bash
repo init -u https://github.com/LineageOS/android.git -b lineage-24.0 --git-lfs
git clone https://github.com/GMB8281/local_manifests_dw99 \
    -b lineage-24.0 .repo/local_manifests
repo sync -c -j8 --force-sync --no-clone-bundle --no-tags
```

Requisitos observados na prática: a análise do Soong no Android 17 precisa de
muita RAM. Com 32 GiB físicos, um zram `zstd` de ~2x a RAM chegou a guardar 35,8 GB
de dados em 5,5 GB de memória; um build completo em laptop de 16 GiB + zram levou
17,5 h. Dimensione a VPS com folga (RAM > 32 GiB, ou RAM + zram/swap generoso) e
disco com >250 GB livres.

Transferir à mão: `~/DW99_firmware_analysis/` e `~/Tools/` (ver §11).

---

## 16. Ordem estrita dos próximos passos

1. Resolver o bloqueio do fsgen e obter `out/host/linux-x86/bin/dtbToolSprd`.
2. Validar a ferramenta host reproduzindo o hash `cad43bd2…` a partir do mesmo DTB.
3. Escrever `tools/dw99_legacy_mkbootimg.mk` (hook cedo) e
   `build/tasks/dw99_bootimg.mk` (regras tardias).
4. Remover o bloco prebuilt **por completo** e validar o Kbuild integrado.
5. Integrar `dt.img` SPRD + ramdisks Android 17; remedir tamanhos.
6. Reaplicar AVB, gerar VBMeta, reempacotar DHTB; validar com `avbtool`.
7. Confirmar filesystem real do vendor stock.
8. ROM completa.
9. Só então planejar flash reversível, com `vbmeta_bak` intocado.

---

## 17. Referências

- Guia de memória para build do Android 17 (zram/zstd):
  https://xdaforums.com/t/guide-memory-usage-while-building-an-android-17-based-custom-rom.4801562/
- Discussão sobre consumo do Soong (android-building, com respostas de Dan Willemsen):
  https://groups.google.com/g/android-building/c/SE4cjLQoc9E
- `dtbtool-sprd` (BSD-3-Clause, Linux Foundation): fonte em `tools/dtbtool-sprd/`.
