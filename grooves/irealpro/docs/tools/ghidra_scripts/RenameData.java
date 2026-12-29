import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.symbol.*;
import java.io.*;
import java.nio.file.*;

public class RenameData extends GhidraScript {
    public void run() throws Exception {
        String tsv = "/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/data_names.tsv";
        if (getScriptArgs().length > 0) tsv = getScriptArgs()[0];
        AddressSpace sp = currentProgram.getAddressFactory().getDefaultAddressSpace();
        SymbolTable st = currentProgram.getSymbolTable();
        StringBuilder sb = new StringBuilder();
        for (String line : Files.readAllLines(Paths.get(tsv))) {
            line = line.trim();
            if (line.isEmpty() || line.startsWith("#")) continue;
            String[] parts = line.split("\\t");
            if (parts.length < 2) continue;
            long addr = Long.decode(parts[0]);
            String name = parts[1].trim();
            Address a = sp.getAddress(addr);
            Symbol s = st.getPrimarySymbol(a);
            if (s != null) {
                String old = s.getName();
                s.setName(name, SourceType.USER_DEFINED);
                sb.append(old).append(" -> ").append(name)
                  .append(" @ ").append(a).append('\n');
            } else {
                st.createLabel(a, name, SourceType.USER_DEFINED);
                sb.append("label ").append(name)
                  .append(" @ ").append(a).append('\n');
            }
        }
        FileWriter fw = new FileWriter("/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/renamed_data.txt");
        fw.write(sb.toString()); fw.close();
        println(sb.toString());
    }
}
