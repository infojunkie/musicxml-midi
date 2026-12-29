import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.scalar.Scalar;
import java.io.*;

public class FindIndirectCalls extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        long lo = Long.decode(args[0]);
        long hi = Long.decode(args[1]);
        StringBuilder sb = new StringBuilder();
        Listing listing = currentProgram.getListing();
        InstructionIterator it = listing.getInstructions(true);
        while (it.hasNext()) {
            Instruction insn = it.next();
            String mnem = insn.getMnemonicString().toUpperCase();
            if (!(mnem.startsWith("CALL") || mnem.startsWith("JMP"))) continue;
            boolean hasMem = false, hit = false;
            for (int opi = 0; opi < insn.getNumOperands(); opi++) {
                Object[] objs = insn.getOpObjects(opi);
                for (Object o : objs) {
                    if (o instanceof Scalar) {
                        Scalar s = (Scalar)o;
                        long v = s.getUnsignedValue();
                        if (v >= lo && v <= hi) hit = true;
                    }
                }
            }
            if (hit) {
                Function f = getFunctionContaining(insn.getAddress());
                sb.append(insn.getAddress()).append(' ')
                  .append(insn.toString()).append(' ')
                  .append(f == null ? "?" : f.getName() + "@" + f.getEntryPoint())
                  .append('\n');
            }
        }
        FileWriter fw = new FileWriter("/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/indirect_calls.txt");
        fw.write(sb.toString()); fw.close();
        println("wrote indirect_calls.txt: " + sb.length() + " chars");
    }
}
