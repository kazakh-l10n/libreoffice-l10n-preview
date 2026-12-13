# Preview LibreOffice UI translations

This tool lets you test LibreOffice interface translations in the application. Edit the PO files in your working folder, then launch a preview to see your changes in context. The preview uses a separate user profile and leaves your LibreOffice installation unchanged.

## Requirements

- LibreOffice with support for the interface language you want to preview
- Python 3.9 or later, with Tkinter for the graphical launcher and `polib` and `lxml` libraries installed

## Python setup

Using a virtual environment is recommended. I use `venv` module and my virtual environment on Windows is `%USERPROFILE%\venv-po`. When you install yours, edit the bat file to specify your python path.

## Prepare the translation files

1. Download the ZIP archive of **all UI translations for one language** from [LibreOffice Weblate](https://translations.documentfoundation.org/). Extract the archive with its directory structure intact.
2. Locate the locale folder whose immediate subfolders include `officecfg/`, `sc/` and `sw/`. In the Kazakh master export, this is `libo_ui-master/instsetoo_nativeinc_openofficewindowsmsi_languages/kk/`.
3. Copy the entire locale folder to a folder named `original` alongside this repository. Copy `original` to a second folder named `review` and make your edits there. This keeps an original copy for comparison and puts the working copy at the default location, `../review/`.

## Preview your changes

Edit and save a PO file in your `review` folder. On Windows, double-click `preview.bat`. You can also run `python preview_gui.py`.

1. Select **Browse** and choose your working folder.
2. Enter the language code. **Include fuzzy translations** is selected by default.
3. Select **Start preview**. Check the activity log for compilation results and errors.

![Preview launcher showing the PO folder, language, and activity log](launcher.png)

Writer opens first. To review a Calc translation, select **File → New → Spreadsheet**. After each edit, save the PO file, close all preview windows and select **Start preview** again.

The comparison below shows the original LibreOffice interface on the left and the preview with the revised translations on the right.

![Two LibreOffice windows side by side, with the original translations on the left and the revised translations on the right](lo-edit.png)

The launcher saves your choices to the local `preview.ini` file when you select **Save settings** or **Start preview**.

## Command line

With your virtual environment active, run `python preview.py` to preview Kazakh (`kk`) from `../review/`. Use `--lang` and `--po-dir` to select another language or folder.

```sh
python preview.py --lang fr --po-dir ../translations/source/fr
```

| Option | Purpose |
| --- | --- |
| `--no-fuzzy` | Exclude fuzzy translations. |
| `--source PATH` | Select a LibreOffice installation by its directory containing `program/`. |
| `--preview-dir PATH` | Set the output directory. The default is `.preview/`. On Windows, use the same drive as LibreOffice. |

Run `python preview.py --help` for the full list of options.

To reset the LibreOffice preview profile, close all preview windows and delete the profile directory. Its default location is `.preview/<version>/<lang>/profile/`. The next preview creates a new profile.
