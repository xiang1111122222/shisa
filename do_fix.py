import re

fp = r'C:\Users\坐在亭子里\Documents\狮萨\frontend\src\app\papers\_id_\page.tsx'
content = open(fp, 'r', encoding='utf-8').read()

idx = content.find('readingMode === "side"')
section_end = content.find('</section>', idx)
tern_end = content.rfind(')', idx, section_end) + 1

# Build the new side-by-side mode
new_mode = '''
readingMode === "side" ? (
            <div className="flex -mx-4 sm:-mx-6 min-h-[80vh]">
              <div className="w-1/2 overflow-y-auto bg-white dark:bg-gray-900 border-r border-gray-200 dark:border-gray-800 p-4">
                {translating ? (
                  <div className="flex flex-col items-center justify-center py-20 text-gray-400">
                    <svg className="animate-spin h-10 w-10 mb-4 text-primary-500" viewBox="0 0 24 24" fill="none"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/></svg>
                    <p className="text-sm font-medium">AI\u5b66\u672f\u7ffb\u8bd1\u4e2d...</p>
                  </div>
                ) : translatedText ? (
                  <PageViewer text={translatedText} paper={paper} pdfUrl={pdfUrl} />
                ) : null}
              </div>
              <div className="w-1/2 overflow-y-auto bg-gray-100 dark:bg-gray-800">
                {pdfUrl ? <iframe id="pdf-viewer" src={pdfUrl} className="w-full" style={{ border: "none", minHeight: "2000px" }} title="PDF Original" /> : <p className="text-gray-400 text-sm p-4">PDF\u4e0d\u53ef\u7528</p>}
              </div>
            </div>
          )'''

content = content[:idx] + new_mode + content[tern_end:]

open(fp, 'w', encoding='utf-8').write(content)
print(f'Replaced side mode section. New file size: {len(content)}')
