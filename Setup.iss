; Change this filename when replacing the artwork to refresh Windows icon caches.
#define ShortcutIcon "jcd-icon-v2.ico"
[Setup]
AppId=JumboCutDownloader.Online
AppName=Jumbo Cut Downloader
AppVersion=1.6.2
DefaultDirName={localappdata}\Programs\Jumbo Cut Downloader
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
DisableProgramGroupPage=yes
DisableWelcomePage=no
WizardStyle=modern
ShowLanguageDialog=yes
UsePreviousLanguage=no
SetupIconFile=jcd_icon.ico
UninstallDisplayIcon={app}\_internal\{#ShortcutIcon}
OutputDir=dist
OutputBaseFilename=JumboCutDownloader-1.6.2-Setup
Compression=lzma2/fast
SolidCompression=yes
ArchiveExtraction=full
ExtraDiskSpaceRequired=240000000
CloseApplications=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[Messages]
en.WelcomeLabel2=Setup will download yt-dlp, EJS, Deno and FFmpeg from PyPI and GitHub. An internet connection is required.%n%nAll components will be installed in the application folder. You do not need to install Python separately.
en.ReadyLabel2a=Click Install to download and verify components, then install Jumbo Cut Downloader.
ru.WelcomeLabel2=Установщик скачает yt-dlp, модуль EJS, Deno и FFmpeg с PyPI и GitHub. Для этого потребуется подключение к интернету.%n%nВсе компоненты будут установлены в папку программы. Устанавливать Python отдельно не нужно.
ru.ReadyLabel2a=Нажмите «Установить», чтобы скачать компоненты, проверить их и установить программу.

[CustomMessages]
en.Launch=Launch Jumbo Cut Downloader
ru.Launch=Запустить Jumbo Cut Downloader
en.Components=Downloading components
ru.Components=Загрузка компонентов
en.Verify=Downloading and verifying files from PyPI and GitHub
ru.Verify=Получение и проверка файлов с PyPI и GitHub
en.Unpack=Extracting components…
ru.Unpack=Распаковка компонентов…
en.Failed=Could not prepare components. Check your connection and try again.
ru.Failed=Не удалось подготовить компоненты. Проверьте подключение и повторите установку.

[Tasks]
Name: desktopicon; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[Files]
Source: "jcd_icon.ico"; DestDir: "{app}\_internal"; DestName: "{#ShortcutIcon}"; Flags: ignoreversion
Source: "dist\JumboCutDownloader\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{tmp}\packages\*"; DestDir: "{app}\_internal"; Flags: external recursesubdirs ignoreversion
Source: "{tmp}\video\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"; DestDir: "{app}\_internal"; DestName: "ffmpeg.exe"; Flags: external ignoreversion

Source: "languages\en.txt"; Languages: en; DestDir: "{app}\_internal"; DestName: "language.txt"; Flags: ignoreversion
Source: "languages\ru.txt"; Languages: ru; DestDir: "{app}\_internal"; DestName: "language.txt"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\Jumbo Cut Downloader"; Filename: "{app}\JumboCutDownloader.exe"; IconFilename: "{app}\_internal\{#ShortcutIcon}"; IconIndex: 0
Name: "{userdesktop}\Jumbo Cut Downloader"; Filename: "{app}\JumboCutDownloader.exe"; IconFilename: "{app}\_internal\{#ShortcutIcon}"; IconIndex: 0; Tasks: desktopicon

[Run]
Filename: "{app}\JumboCutDownloader.exe"; Description: "{cm:Launch}"; Flags: postinstall nowait skipifsilent

Filename: "{app}\JumboCutDownloader.exe"; Flags: nowait skipifnotsilent; Check: IsAppUpdate

[Code]
function IsAppUpdate: Boolean;
begin
  Result := WizardSilent and (ExpandConstant('{param:JCDUPDATE|0}') = '1');
end;


var
  Page: TDownloadWizardPage;

procedure InitializeWizard;
begin
  Page := CreateDownloadPage(CustomMessage('Components'), CustomMessage('Verify'), nil);
  Page.ShowBaseNameInsteadOfUrl := True;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID <> wpReady then Exit;
  Page.Clear;
  Page.Add('https://files.pythonhosted.org/packages/c8/b0/648ddb4e9c0a03af66f85e363f8034def1ca281c48e73118238e00676299/yt_dlp-2026.12.12-py3-none-any.whl', 'yt-dlp.zip', '76b13e5485f34841bf10807be1103bb9d8e0551c0aef9aedbfd0e8eb69d9d974');
  Page.Add('https://files.pythonhosted.org/packages/96/5b/283da7401a1450e3da44781dc95c6877ffb66769094e4cccf2a3f5443a66/yt_dlp_ejs-0.9.0-py3-none-any.whl', 'EJS.zip', '26645e3c6ef8cf9fe1ecd99fbbc56c4e2571ee00d0e405bf042b8ceeed55659b');
  Page.Add('https://github.com/denoland/deno/releases/download/v2.9.8/deno-x86_64-pc-windows-msvc.zip', 'Deno.zip', 'cba84b26e0df5ae7f74fc66b86a95b866872a86292ebd84fa1e959927edd93bf');
  Page.Add('https://files.pythonhosted.org/packages/2c/c6/fa760e12a2483469e2bf5058c5faff664acf66cadb4df2ad6205b016a73d/imageio_ffmpeg-0.6.0-py3-none-win_amd64.whl', 'FFmpeg.zip', '02fa47c83703c37df6bfe4896aab339013f62bf02c5ebf2dce6da56af04ffc0a');
  Page.Show;
  try
    try
      Page.Download;
      Page.SetText(CustomMessage('Unpack'), '');
      ExtractArchive(ExpandConstant('{tmp}\yt-dlp.zip'), ExpandConstant('{tmp}\packages'), '', True, nil);
      ExtractArchive(ExpandConstant('{tmp}\EJS.zip'), ExpandConstant('{tmp}\packages'), '', True, nil);
      ExtractArchive(ExpandConstant('{tmp}\Deno.zip'), ExpandConstant('{tmp}\packages'), '', True, nil);
      ExtractArchive(ExpandConstant('{tmp}\FFmpeg.zip'), ExpandConstant('{tmp}\video'), '', True, nil);
    except
      Result := False;
      Log(GetExceptionMessage);
      if not Page.AbortedByUser then
        SuppressibleMsgBox(CustomMessage('Failed') + #13#10 + GetExceptionMessage, mbError, MB_OK, IDOK);
    end;
  finally
    Page.Hide;
  end;
end;
